from __future__ import annotations

import logging
import os
import platform as py_platform
from pathlib import Path
from typing import Any

from persona_forge.engines.base import (
    EngineAdapter,
    EngineLaunchRequest,
    EngineStatus,
    LaunchedSession,
)
from persona_forge.models import IdentitySpec

logger = logging.getLogger("persona_forge.engines.clearcote")


def resolve_clearcote_release(
    system: str | None = None,
    machine: str | None = None,
) -> dict[str, Any]:
    """Resolve the Clearcote open-source Chromium release artifact for Linux x64, Linux ARM64, Windows x64, or macOS ARM64."""
    from clearcote import release as cc_release

    sys_name = (system or py_platform.system()).lower()
    mach = (machine or py_platform.machine()).lower()

    if sys_name.startswith("linux"):
        if mach in ("aarch64", "arm64"):
            plat_key = "linux-arm64"
        elif mach in ("x86_64", "amd64"):
            plat_key = "linux"
        else:
            raise RuntimeError(f"Unsupported Linux architecture for Clearcote: {mach}")
    elif sys_name.startswith("win"):
        plat_key = "win32"
    elif sys_name == "darwin":
        plat_key = "darwin"
    else:
        raise RuntimeError(f"Unsupported OS for Clearcote: {sys_name}")

    info = dict(cc_release.PLATFORMS[plat_key])
    info["platform_key"] = plat_key
    info["arch"] = f"{sys_name}/{mach}"
    return info


def build_clearcote_args(identity: IdentitySpec, relay_url: str | None = None) -> list[str]:
    """Map declarative IdentitySpec to Clearcote C++ Chromium switches."""
    from clearcote import fingerprint_args, webrtc_default_deny_args

    opts: dict[str, Any] = {
        "fingerprint": identity.seed,
        "platform": identity.os,
        "platform_version": identity.ua_ch.platform_version,
        "gpu_vendor": identity.webgl.vendor,
        "gpu_renderer": identity.webgl.renderer,
        "screen_width": identity.screen.width,
        "screen_height": identity.screen.height,
        "avail_width": identity.screen.avail_width,
        "avail_height": identity.screen.avail_height,
        "color_depth": identity.screen.color_depth,
        "device_pixel_ratio": identity.screen.device_pixel_ratio,
        "hardware_concurrency": identity.hardware.concurrency,
        "device_memory": identity.hardware.device_memory,
        "max_touch_points": identity.hardware.max_touch_points,
        "timezone": identity.timezone,
        "accept_language": identity.accept_language,
    }
    args = list(fingerprint_args(opts))
    if identity.webrtc_policy != "allow_all":
        args.extend(webrtc_default_deny_args(args))

    args.extend(
        [
            "--no-sandbox",
            "--disable-dev-shm-usage",
            f"--window-size={identity.window.outer_width},{identity.window.outer_height}",
        ]
    )
    if relay_url:
        # Ensure Chromium routes even loopback targets through the per-profile fail-closed relay
        args.append("--proxy-bypass-list=<-loopback>")
    return args


class ClearcoteAdapter(EngineAdapter):
    """Pluggable EngineAdapter for Clearcote Browser (Chromium, BSD-3-Clause, Linux x64 + ARM64)."""

    name = "clearcote"
    display_name = "Clearcote (Chromium)"
    browser_family = "chromium"
    license_name = "BSD-3-Clause"
    supported_arches = ("linux/x86_64", "linux/arm64", "windows/x64", "darwin/arm64")

    def _find_cached_binary(self) -> tuple[str | None, str | None]:
        try:
            import clearcote

            builds = clearcote.list_cached_builds()
            if builds:
                latest = builds[-1]
                if isinstance(latest, dict):
                    exe = latest.get("executable") or latest.get("path")
                    ver = latest.get("version") or latest.get("tag")
                    if exe and Path(str(exe)).exists():
                        return str(exe), str(ver) if ver else None
                elif isinstance(latest, (str, Path)) and Path(latest).exists():
                    return str(latest), None
            # Check standard cache path from RELEASE tag
            rel = resolve_clearcote_release()
            cache_base = Path.home() / ".cache" / "clearcote" / rel["tag"] / "browser" / rel.get("binary", "chrome")
            if cache_base.exists():
                return str(cache_base), str(rel.get("version"))
        except Exception:
            pass
        return None, None

    def status(self) -> EngineStatus:
        arch = f"{py_platform.system().lower()}/{py_platform.machine().lower()}"
        try:
            rel = resolve_clearcote_release()
            exe_path, ver = self._find_cached_binary()
            if exe_path:
                return EngineStatus(
                    name=self.name,
                    display_name=self.display_name,
                    browser_family=self.browser_family,
                    license_name=self.license_name,
                    supported_arches=self.supported_arches,
                    available=True,
                    installed_path=exe_path,
                    version=ver or str(rel.get("version")),
                    arch=arch,
                    note=f"Ready (Chromium BSD-3-Clause, {rel['platform_key']} · {rel['tag']}).",
                )
            return EngineStatus(
                name=self.name,
                display_name=self.display_name,
                browser_family=self.browser_family,
                license_name=self.license_name,
                supported_arches=self.supported_arches,
                available=False,
                version=str(rel.get("version")),
                arch=arch,
                note=f"Binary not downloaded yet ({rel['asset']}). Run './persona-forge engines install clearcote'.",
            )
        except Exception as exc:
            return EngineStatus(
                name=self.name,
                display_name=self.display_name,
                browser_family=self.browser_family,
                license_name=self.license_name,
                supported_arches=self.supported_arches,
                available=False,
                arch=arch,
                note=f"Clearcote unavailable ({type(exc).__name__}: {exc}).",
            )

    def install(self) -> EngineStatus:
        import clearcote

        clearcote.ensure_binary(quiet=False)
        return self.status()

    async def launch(self, req: EngineLaunchRequest) -> LaunchedSession:
        import clearcote
        from playwright.async_api import async_playwright

        exe_path, _ = self._find_cached_binary()
        if not exe_path:
            exe_path = str(clearcote.ensure_binary(quiet=True))

        req.user_data_dir.mkdir(parents=True, exist_ok=True)
        args = build_clearcote_args(req.identity, relay_url=req.relay_url)
        effective_headless = False if req.display else req.headless

        launch_kwargs: dict[str, Any] = {
            "user_data_dir": str(req.user_data_dir),
            "executable_path": exe_path,
            "headless": effective_headless,
            "args": args,
            "locale": req.identity.locale,
            "timezone_id": req.identity.timezone,
            "viewport": {
                "width": req.identity.window.inner_width,
                "height": req.identity.window.inner_height,
            },
        }
        if req.display:
            env = dict(os.environ)
            env["DISPLAY"] = req.display
            launch_kwargs["env"] = env
        if req.relay_url:
            launch_kwargs["proxy"] = {"server": req.relay_url}

        pw = await async_playwright().start()
        try:
            ctx = await pw.chromium.launch_persistent_context(**launch_kwargs)
        except Exception:
            await pw.stop()
            raise

        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        if req.start_url:
            try:
                await page.goto(req.start_url, wait_until="domcontentloaded", timeout=15000)
            except Exception as exc:
                logger.warning("Initial navigation to start_url failed for profile=%s: %s", req.profile_id, type(exc).__name__)

        logger.info(
            "Launched Clearcote session for profile=%s headless=%s display=%s proxy_relay=%s",
            req.profile_id,
            effective_headless,
            req.display or "none",
            req.relay_url or "direct",
        )
        return LaunchedSession(
            profile_id=req.profile_id,
            engine_name=self.name,
            headless=effective_headless,
            context=ctx,
            handle=pw,
            relay_url=req.relay_url,
            metadata={"executable_path": exe_path},
        )

    async def stop(self, session: LaunchedSession) -> None:
        try:
            await session.context.close()
        except Exception as exc:
            logger.warning("Error closing Clearcote context for profile=%s: %s", session.profile_id, type(exc).__name__)
        try:
            await session.handle.stop()
        except Exception as exc:
            logger.warning("Error stopping Playwright handle for profile=%s: %s", session.profile_id, type(exc).__name__)
        logger.info("Stopped Clearcote session for profile=%s", session.profile_id)
