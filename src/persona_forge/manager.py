from __future__ import annotations

import logging
import secrets
from dataclasses import dataclass
from pathlib import Path

from persona_forge.config import AppConfig
from persona_forge.crypto import SecretBox
from persona_forge.engines.base import EngineLaunchRequest, LaunchedSession
from persona_forge.engines.registry import EngineRegistry, default_registry
from persona_forge.identity.generator import generate_identity
from persona_forge.identity.validator import validate_profile_consistency
from persona_forge.logging_setup import configure_logging, secret_registry
from persona_forge.models import (
    GeoIPResult,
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


class LaunchBlockedError(Exception):
    def __init__(self, report: ValidationReport) -> None:
        self.report = report
        blocked = [f"{r.id}: {r.reason}" for r in report.rules if r.status == "block"]
        super().__init__("Launch blocked by consistency engine: " + "; ".join(blocked))


@dataclass
class ActiveProfileRuntime:
    session: LaunchedSession
    relay: LocalProxyRelay | None


class ProfileManager:
    """Central orchestrator for profiles, consistency validation, proxy relays, and browser engines."""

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
        # Re-run consistency validation with fresh GeoIP context
        self.validate_profile(profile_id)
        logger.info("Probed proxy for profile=%s ok=%s exit_ip=%s", profile_id, res.ok, res.exit_ip)
        return res

    async def launch_profile(
        self,
        profile_id: str,
        *,
        headless: bool = True,
        start_url: str | None = None,
    ) -> ProfileRecord:
        rec = self.store.get(profile_id)
        if rec is None:
            raise KeyError(f"Profile '{profile_id}' not found")
        if profile_id in self._active:
            return rec

        # Mandatory pre-launch consistency gate
        report = self.validate_profile(profile_id)
        if not report.can_launch:
            logger.warning(
                "Blocked launch for profile=%s due to %d consistency rule violation(s)",
                profile_id,
                report.block_count,
            )
            raise LaunchBlockedError(report)

        adapter = self.registry.get(rec.engine)
        eng_status = adapter.status()
        if not eng_status.available:
            raise RuntimeError(f"Engine '{rec.engine}' is not available: {eng_status.note}")

        relay: LocalProxyRelay | None = None
        relay_url: str | None = None
        relay_host: str | None = None
        relay_port: int | None = None

        if rec.proxy.enabled:
            upstream = self._build_upstream(rec)
            relay = LocalProxyRelay(upstream=upstream, profile_id=profile_id)
            relay_host, relay_port = await relay.start()
            relay_url = relay.local_url

        try:
            session = await adapter.launch(
                EngineLaunchRequest(
                    profile_id=profile_id,
                    identity=rec.identity,
                    user_data_dir=Path(rec.user_data_dir),
                    headless=headless,
                    relay_url=relay_url,
                    start_url=start_url,
                )
            )
        except Exception as exc:
            if relay is not None:
                await relay.stop()
            err_state = RuntimeState(status="error", last_error=f"{type(exc).__name__}: {exc}")
            self.store.save_runtime(profile_id, err_state)
            raise

        self._active[profile_id] = ActiveProfileRuntime(session=session, relay=relay)
        self.store.save_runtime(
            profile_id,
            RuntimeState(
                status="running",
                engine=rec.engine,
                relay_host=relay_host,
                relay_port=relay_port,
                headless=headless,
                started_at=utc_now_iso(),
            ),
        )
        updated = self.store.get(profile_id)
        assert updated is not None
        return updated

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

        self.store.save_runtime(profile_id, RuntimeState(status="stopped"))
        updated = self.store.get(profile_id)
        assert updated is not None
        return updated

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
