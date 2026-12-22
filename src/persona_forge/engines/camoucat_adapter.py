from __future__ import annotations

import logging
import os
import platform as py_platform
from typing import Any

from persona_forge.engines.base import (
    EngineAdapter,
    EngineLaunchRequest,
    EngineStatus,
    LaunchedSession,
)
from persona_forge.models import IdentitySpec

logger = logging.getLogger("persona_forge.engines.camoucat")


def _build_camoucat_config(identity: IdentitySpec) -> dict[str, Any]:
    cfg: dict[str, Any] = {
        "navigator.userAgent": identity.user_agent,
        "navigator.platform": identity.platform,
        "navigator.oscpu": identity.oscpu,
        "navigator.hardwareConcurrency": identity.hardware.concurrency,
        "navigator.maxTouchPoints": identity.hardware.max_touch_points,
        "navigator.language": identity.locale,
        "headers.User-Agent": identity.user_agent,
        "headers.Accept-Language": identity.accept_language,
        "screen.width": identity.screen.width,
        "screen.height": identity.screen.height,
        "screen.availWidth": identity.screen.avail_width,
        "screen.availHeight": identity.screen.avail_height,
        "screen.colorDepth": identity.screen.color_depth,
        "screen.pixelDepth": identity.screen.color_depth,
        "window.outerWidth": identity.window.outer_width,
        "window.outerHeight": identity.window.outer_height,
        "window.innerWidth": identity.window.inner_width,
        "window.innerHeight": identity.window.inner_height,
        "window.devicePixelRatio": identity.screen.device_pixel_ratio,
        "timezone": identity.timezone,
        "webGl:vendor": identity.webgl.vendor,
        "webGl:renderer": identity.webgl.renderer,
    }
    if "-" in identity.locale:
        lang, region = identity.locale.split("-", 1)
        cfg["locale:language"] = lang
        cfg["locale:region"] = region
    else:
        cfg["locale:language"] = identity.locale
    return cfg


class CamoucatAdapter(EngineAdapter):
    name = "camoucat"
    display_name = "Camoucat (Firefox)"
    browser_family = "firefox"
    license_name = "MPL-2.0"
    supported_arches = ("linux/x86_64", "linux/arm64")

    def status(self) -> EngineStatus:
        arch = f"{py_platform.system().lower()}/{py_platform.machine().lower()}"
        try:
            from camoucat.pkgman import camoucat_path, installed_verstr

            path = str(camoucat_path())
            ver = None
            try:
                ver = str(installed_verstr())
            except Exception:
                pass
            return EngineStatus(
                name=self.name,
                display_name=self.display_name,
                browser_family=self.browser_family,
                license_name=self.license_name,
                supported_arches=self.supported_arches,
                available=True,
                installed_path=path,
                version=ver,
                arch=arch,
                note="Ready (Firefox anti-detect engine with native C++ fingerprint hooks).",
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
                note=f"Not installed or unavailable ({type(exc).__name__}). Run './persona-forge engines install camoucat'.",
            )

    def install(self) -> EngineStatus:
        import subprocess
        import sys

        subprocess.run([sys.executable, "-m", "camoucat", "fetch"], check=True)
        return self.status()

    async def launch(self, req: EngineLaunchRequest) -> LaunchedSession:
        from camoucat import AsyncCamoucat

        req.user_data_dir.mkdir(parents=True, exist_ok=True)
        config = _build_camoucat_config(req.identity)

        block_webrtc = req.identity.webrtc_policy != "allow_all"
        firefox_user_prefs: dict[str, Any] = {
            "media.peerconnection.enabled": not block_webrtc,
            "media.peerconnection.ice.default_address_only": True,
            "media.peerconnection.ice.no_host": True,
            "media.peerconnection.ice.proxy_only_if_behind_proxy": True,
            "network.proxy.socks_remote_dns": True,
            "network.proxy.allow_hijacking_localhost": True,
            "network.proxy.no_proxies_on": "",
        }

        effective_headless = False if req.display else req.headless
        kwargs: dict[str, Any] = {
            "persistent_context": True,
            "user_data_dir": str(req.user_data_dir),
            "headless": effective_headless,
            "os": req.identity.os,
            "block_webrtc": block_webrtc,
            "geoip": False,
            "canvas_noise": False,
            "locale": req.identity.languages,
            "config": config,
            "firefox_user_prefs": firefox_user_prefs,
            "i_know_what_im_doing": True,
        }
        if req.display:
            env = dict(os.environ)
            env["DISPLAY"] = req.display
            kwargs["env"] = env
        if req.relay_url:
            kwargs["proxy"] = {"server": req.relay_url}

        cm = AsyncCamoucat(**kwargs)
        ctx = await cm.__aenter__()
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        if req.start_url:
            try:
                await page.goto(req.start_url, wait_until="domcontentloaded", timeout=15000)
            except Exception as exc:
                logger.warning("Initial navigation to start_url failed for profile=%s: %s", req.profile_id, type(exc).__name__)

        logger.info(
            "Launched Camoucat session for profile=%s headless=%s display=%s proxy_relay=%s",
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
            handle=cm,
            relay_url=req.relay_url,
        )

    async def stop(self, session: LaunchedSession) -> None:
        try:
            await session.handle.__aexit__(None, None, None)
        except Exception as exc:
            logger.warning("Error closing Camoucat session for profile=%s: %s", session.profile_id, type(exc).__name__)
        logger.info("Stopped Camoucat session for profile=%s", session.profile_id)
