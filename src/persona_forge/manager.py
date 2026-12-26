from __future__ import annotations

import logging
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from persona_forge.audit.runner import (
    LocalAuditServer,
    compare_audit_reports,
    list_audit_reports,
    load_latest_audit_report,
    save_audit_report,
)
from persona_forge.config import AppConfig
from persona_forge.cookies.codec import (
    parse_cookies_json,
    parse_cookies_netscape,
    read_firefox_cookies_sqlite,
    serialize_cookies_json,
    serialize_cookies_netscape,
    write_firefox_cookies_sqlite,
)
from persona_forge.crypto import SecretBox
from persona_forge.display.server_mode import ServerDisplayManager, ServerDisplaySession
from persona_forge.engines.base import EngineLaunchRequest, LaunchedSession
from persona_forge.engines.registry import EngineRegistry, default_registry
from persona_forge.identity.generator import generate_identity
from persona_forge.identity.validator import validate_profile_consistency
from persona_forge.logging_setup import configure_logging, secret_registry
from persona_forge.models import (
    CookieFormat,
    GeoIPResult,
    LaunchMode,
    ProfileCreateRequest,
    ProfileRecord,
    ProfileUpdateRequest,
    RuntimeState,
    SeedGenerateRequest,
    ValidationReport,
    utc_now_iso,
)
from persona_forge.proxy.probe import probe_proxy_geoip
from persona_forge.proxy.relay import LocalProxyRelay, UpstreamProxy
from persona_forge.storage.store import ProfileStore

logger = logging.getLogger("persona_forge.manager")


class ConcurrencyLimitError(Exception):
    def __init__(self, running: int, limit: int) -> None:
        self.running = running
        self.limit = limit
        super().__init__(f"Concurrency limit reached: {running}/{limit} profiles running. Stop another profile first.")


class LaunchBlockedError(Exception):
    def __init__(self, report: ValidationReport) -> None:
        self.report = report
        blocked = [f"{r.id}: {r.reason}" for r in report.rules if r.status == "block"]
        super().__init__("Launch blocked by consistency engine: " + "; ".join(blocked))


@dataclass
class ActiveProfileRuntime:
    session: LaunchedSession
    relay: LocalProxyRelay | None
    display_session: ServerDisplaySession | None = None


class ProfileManager:
    """Central orchestrator for profiles, consistency validation, proxy relays, server display, audits, cookies, and browser engines."""

    def __init__(
        self,
        config: AppConfig,
        registry: EngineRegistry | None = None,
    ) -> None:
        self.config = config
        self.config.ensure_dirs()
        if config.api_token:
            secret_registry.register(config.api_token)
        configure_logging(config.log_file)

        self.secret_box = SecretBox(config.key_path)
        self.store = ProfileStore(config.db_path, config.profiles_dir, self.secret_box)
        self.store.reset_all_runtime_states()
        self.registry = registry or default_registry()
        self.display_manager = ServerDisplayManager(bind_host="127.0.0.1")
        self._active: dict[str, ActiveProfileRuntime] = {}

    def preview_seed(self, req: SeedGenerateRequest) -> tuple[dict, ValidationReport]:
        identity = generate_identity(
            seed=req.seed,
            os_name=req.os,
            engine=req.engine,
            timezone=req.timezone,
            locale=req.locale,
        )
        report = validate_profile_consistency(identity, engine=req.engine)
        return identity.model_dump(mode="json"), report

    def create_profile(self, req: ProfileCreateRequest) -> ProfileRecord:
        profile_id = f"pf-{secrets.token_hex(4)}"
        identity = req.identity or generate_identity(
            seed=req.seed,
            os_name=req.os,
            engine=req.engine,
            timezone=req.timezone,
            locale=req.locale,
        )
        report = validate_profile_consistency(
            identity,
            engine=req.engine,
            proxy=req.proxy,
            profile_id=profile_id,
        )
        record = self.store.create(
            profile_id=profile_id,
            name=req.name.strip(),
            notes=req.notes,
            engine=req.engine,
            identity=identity,
            proxy=req.proxy,
            validation=report,
        )
        logger.info(
            "Created profile id=%s name=%s engine=%s os=%s consistency=%s",
            record.id,
            record.name,
            record.engine,
            record.identity.os,
            report.overall_status,
        )
        return record

    def list_profiles(self) -> list[ProfileRecord]:
        return self.store.list_all()

    def get_profile(self, profile_id: str) -> ProfileRecord | None:
        return self.store.get(profile_id)

    def get_identity_yaml(self, profile_id: str) -> str:
        return self.store.read_identity_yaml(profile_id)

    def update_profile(self, profile_id: str, req: ProfileUpdateRequest) -> ProfileRecord:
        existing = self.store.get(profile_id)
        if existing is None:
            raise KeyError(f"Profile '{profile_id}' not found")

        updated = self.store.update(
            profile_id,
            name=req.name,
            notes=req.notes,
            engine=req.engine,
            identity=req.identity,
            proxy=req.proxy,
        )
        report = validate_profile_consistency(
            updated.identity,
            engine=updated.engine,
            proxy=updated.proxy,
            geoip=updated.geoip,
            profile_id=profile_id,
        )
        self.store.save_validation(profile_id, report)
        final = self.store.get(profile_id)
        assert final is not None
        logger.info("Updated profile id=%s consistency=%s", profile_id, report.overall_status)
        return final

    def validate_profile(self, profile_id: str) -> ValidationReport:
        rec = self.store.get(profile_id)
        if rec is None:
            raise KeyError(f"Profile '{profile_id}' not found")
        report = validate_profile_consistency(
            rec.identity,
            engine=rec.engine,
            proxy=rec.proxy,
            geoip=rec.geoip,
            profile_id=profile_id,
        )
        self.store.save_validation(profile_id, report)
        logger.info(
            "Validated profile id=%s status=%s pass=%d warn=%d block=%d",
            profile_id,
            report.overall_status,
            report.pass_count,
            report.warn_count,
            report.block_count,
        )
        return report

    def _build_upstream(self, rec: ProfileRecord) -> UpstreamProxy:
        pw = self.store.get_decrypted_proxy_password(rec.id)
        return UpstreamProxy(
            scheme=rec.proxy.scheme,
            host=rec.proxy.host,
            port=rec.proxy.port,
            username=rec.proxy.username,
            password=pw,
        )

    async def probe_proxy(self, profile_id: str, probe_url: str | None = None) -> GeoIPResult:
        rec = self.store.get(profile_id)
        if rec is None:
            raise KeyError(f"Profile '{profile_id}' not found")
        if not rec.proxy.enabled:
            res = GeoIPResult(ok=False, source="disabled", error="Proxy is not enabled on this profile.")
            self.store.save_geoip(profile_id, res)
            return res

        upstream = self._build_upstream(rec)
        res = await probe_proxy_geoip(upstream=upstream, profile_id=profile_id, probe_url=probe_url)
        self.store.save_geoip(profile_id, res)
        self.validate_profile(profile_id)
        logger.info("Probed proxy for profile=%s ok=%s exit_ip=%s", profile_id, res.ok, res.exit_ip)
        return res

    async def launch_profile(
        self,
        profile_id: str,
        *,
        headless: bool = True,
        mode: LaunchMode = "local",
        start_url: str | None = None,
    ) -> ProfileRecord:
        rec = self.store.get(profile_id)
        if rec is None:
            raise KeyError(f"Profile '{profile_id}' not found")
        if profile_id in self._active:
            return rec

        report = self.validate_profile(profile_id)
        if not report.can_launch:
            logger.warning(
                "Blocked launch for profile=%s due to %d consistency rule violation(s)",
                profile_id,
                report.block_count,
            )
            raise LaunchBlockedError(report)

        if len(self._active) >= self.config.max_concurrent_profiles:
            raise ConcurrencyLimitError(len(self._active), self.config.max_concurrent_profiles)

        adapter = self.registry.get(rec.engine)
        eng_status = adapter.status()
        if not eng_status.available:
            raise RuntimeError(f"Engine '{rec.engine}' is not available: {eng_status.note}")

        relay: LocalProxyRelay | None = None
        relay_url: str | None = None
        relay_host: str | None = None
        relay_port: int | None = None
        display_session: ServerDisplaySession | None = None

        try:
            if rec.proxy.enabled:
                upstream = self._build_upstream(rec)
                relay = LocalProxyRelay(upstream=upstream, profile_id=profile_id)
                relay_host, relay_port = await relay.start()
                relay_url = relay.local_url

            if mode == "server":
                display_session = await self.display_manager.start(
                    profile_id=profile_id,
                    width=max(1280, rec.identity.window.outer_width),
                    height=max(800, rec.identity.window.outer_height),
                )

            session = await adapter.launch(
                EngineLaunchRequest(
                    profile_id=profile_id,
                    identity=rec.identity,
                    user_data_dir=Path(rec.user_data_dir),
                    headless=(False if mode == "server" else headless),
                    relay_url=relay_url,
                    start_url=start_url,
                    display=display_session.display if display_session else None,
                )
            )
        except Exception as exc:
            if display_session is not None:
                display_session.stop()
            if relay is not None:
                await relay.stop()
            err_state = RuntimeState(status="error", mode=mode, last_error=f"{type(exc).__name__}: {exc}")
            self.store.save_runtime(profile_id, err_state)
            raise

        self._active[profile_id] = ActiveProfileRuntime(
            session=session,
            relay=relay,
            display_session=display_session,
        )
        self.store.save_runtime(
            profile_id,
            RuntimeState(
                status="running",
                engine=rec.engine,
                mode=mode,
                relay_host=relay_host,
                relay_port=relay_port,
                display=display_session.display if display_session else None,
                novnc_port=display_session.novnc_port if display_session else None,
                novnc_url=display_session.novnc_url if display_session else None,
                headless=(False if mode == "server" else headless),
                started_at=utc_now_iso(),
            ),
        )
        updated = self.store.get(profile_id)
        assert updated is not None
        return updated

    @property
    def running_count(self) -> int:
        return len(self._active)

    def get_active_runtime(self, profile_id: str) -> ActiveProfileRuntime | None:
        return self._active.get(profile_id)

    async def stop_profile(self, profile_id: str) -> ProfileRecord:
        rec = self.store.get(profile_id)
        if rec is None:
            raise KeyError(f"Profile '{profile_id}' not found")

        active = self._active.pop(profile_id, None)
        if active is not None:
            adapter = self.registry.get(active.session.engine_name)
            await adapter.stop(active.session)
            if active.relay is not None:
                await active.relay.stop()
            if active.display_session is not None:
                active.display_session.stop()

        self.store.save_runtime(profile_id, RuntimeState(status="stopped"))
        updated = self.store.get(profile_id)
        assert updated is not None
        return updated

    async def _collect_single_audit(self, rec: ProfileRecord, audit_url: str) -> dict[str, Any]:
        adapter = self.registry.get(rec.engine)
        session = await adapter.launch(
            EngineLaunchRequest(
                profile_id=rec.id,
                identity=rec.identity,
                user_data_dir=Path(rec.user_data_dir),
                headless=True,
                relay_url=None,  # Local audit strictly targets ephemeral 127.0.0.1 audit page
            )
        )
        try:
            page = session.context.pages[0] if session.context.pages else await session.context.new_page()
            await page.goto(audit_url, wait_until="domcontentloaded", timeout=20000)
            await page.wait_for_function("() => document.getElementById('status')?.dataset?.done === 'true'", timeout=15000)
            raw_json = await page.evaluate("() => document.getElementById('output')?.textContent || '{}'")
            import json
            result = json.loads(raw_json)
            assert isinstance(result, dict)
            result["profile_id"] = rec.id
            result["profile_name"] = rec.name
            result["engine"] = rec.engine
            result["seed"] = rec.identity.seed
            return result
        finally:
            await adapter.stop(session)

    async def run_audit(self, profile_id: str, *, compare_restart: bool = False) -> dict[str, Any]:
        rec = self.store.get(profile_id)
        if rec is None:
            raise KeyError(f"Profile '{profile_id}' not found")
        report_val = self.validate_profile(profile_id)
        if not report_val.can_launch:
            raise LaunchBlockedError(report_val)

        was_running = profile_id in self._active
        if was_running:
            await self.stop_profile(profile_id)

        profile_dir = self.store.profile_dir(profile_id)
        previous = load_latest_audit_report(profile_dir)

        audit_srv = LocalAuditServer()
        audit_url = await audit_srv.start()
        try:
            first_report = await self._collect_single_audit(rec, audit_url)
            if compare_restart:
                second_report = await self._collect_single_audit(rec, audit_url)
                second_report["stability_diff"] = compare_audit_reports(first_report, second_report)
                second_report["cross_restart_verified"] = bool(second_report["stability_diff"]["stable"])
                final_report = second_report
            else:
                first_report["stability_diff"] = compare_audit_reports(previous, first_report)
                first_report["cross_restart_verified"] = bool(
                    first_report["stability_diff"]["has_baseline"] and first_report["stability_diff"]["stable"]
                )
                final_report = first_report
        finally:
            await audit_srv.stop()

        save_audit_report(profile_dir, final_report)
        logger.info(
            "Completed local audit for profile=%s engine=%s worker_ok=%s iframe_ok=%s stable=%s",
            profile_id,
            rec.engine,
            final_report.get("consistency", {}).get("worker_matches"),
            final_report.get("consistency", {}).get("iframe_matches"),
            final_report.get("stability_diff", {}).get("stable"),
        )
        return final_report

    def list_audits(self, profile_id: str) -> list[dict[str, Any]]:
        if self.store.get(profile_id) is None:
            raise KeyError(f"Profile '{profile_id}' not found")
        return list_audit_reports(self.store.profile_dir(profile_id))

    def get_latest_audit(self, profile_id: str) -> dict[str, Any] | None:
        if self.store.get(profile_id) is None:
            raise KeyError(f"Profile '{profile_id}' not found")
        return load_latest_audit_report(self.store.profile_dir(profile_id))

    async def export_cookies(self, profile_id: str, fmt: CookieFormat = "json") -> dict[str, Any]:
        rec = self.store.get(profile_id)
        if rec is None:
            raise KeyError(f"Profile '{profile_id}' not found")

        active = self._active.get(profile_id)
        if active is not None:
            raw_cookies = await active.session.context.cookies()
            if not raw_cookies and rec.engine == "camoucat":
                raw_cookies = read_firefox_cookies_sqlite(rec.user_data_dir)
        elif rec.engine == "camoucat":
            raw_cookies = read_firefox_cookies_sqlite(rec.user_data_dir)
        else:
            adapter = self.registry.get(rec.engine)
            session = await adapter.launch(
                EngineLaunchRequest(
                    profile_id=rec.id,
                    identity=rec.identity,
                    user_data_dir=Path(rec.user_data_dir),
                    headless=True,
                )
            )
            try:
                raw_cookies = await session.context.cookies()
            finally:
                await adapter.stop(session)

        logger.info("Exported %d cookies for profile=%s format=%s", len(raw_cookies), profile_id, fmt)
        if fmt == "netscape":
            return {"format": "netscape", "count": len(raw_cookies), "data": serialize_cookies_netscape(raw_cookies)}
        return {"format": "json", "count": len(raw_cookies), "data": serialize_cookies_json(raw_cookies)}

    async def import_cookies(self, profile_id: str, fmt: CookieFormat, data: Any) -> dict[str, Any]:
        rec = self.store.get(profile_id)
        if rec is None:
            raise KeyError(f"Profile '{profile_id}' not found")

        cookies = parse_cookies_netscape(str(data)) if fmt == "netscape" else parse_cookies_json(data)
        active = self._active.get(profile_id)
        if active is not None:
            if cookies:
                await active.session.context.add_cookies(cookies)
        elif rec.engine == "camoucat":
            if cookies:
                write_firefox_cookies_sqlite(rec.user_data_dir, cookies)
        else:
            adapter = self.registry.get(rec.engine)
            session = await adapter.launch(
                EngineLaunchRequest(
                    profile_id=rec.id,
                    identity=rec.identity,
                    user_data_dir=Path(rec.user_data_dir),
                    headless=True,
                )
            )
            try:
                if cookies:
                    await session.context.add_cookies(cookies)
                    await session.context.cookies()
            finally:
                await adapter.stop(session)

        logger.info("Imported %d cookies into profile=%s format=%s", len(cookies), profile_id, fmt)
        return {"imported": len(cookies), "format": fmt, "profile_id": profile_id}

    async def delete_profile(self, profile_id: str) -> bool:
        if profile_id in self._active:
            await self.stop_profile(profile_id)
        deleted = self.store.delete(profile_id)
        if deleted:
            logger.info("Deleted profile id=%s", profile_id)
        return deleted

    async def shutdown(self) -> None:
        for pid in list(self._active.keys()):
            try:
                await self.stop_profile(pid)
            except Exception as exc:
                logger.warning("Error stopping profile=%s during shutdown: %s", pid, type(exc).__name__)
