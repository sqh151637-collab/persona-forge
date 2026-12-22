from __future__ import annotations

from persona_forge.engines.base import EngineAdapter, EngineLaunchRequest, EngineStatus, LaunchedSession
from persona_forge.engines.camoucat_adapter import CamoucatAdapter


class ClearcotePlannedAdapter(EngineAdapter):
    """Phase 2 placeholder adapter for Clearcote Browser (Chromium, BSD-3-Clause, x64 + ARM64)."""

    name = "clearcote"
    display_name = "Clearcote (Chromium)"
    browser_family = "chromium"
    license_name = "BSD-3-Clause"
    supported_arches = ("linux/x86_64", "linux/arm64", "windows/x64")

    def status(self) -> EngineStatus:
        return EngineStatus(
            name=self.name,
            display_name=self.display_name,
            browser_family=self.browser_family,
            license_name=self.license_name,
            supported_arches=self.supported_arches,
            available=False,
            note="Scheduled for Phase 2 (v0.2) — EngineAdapter contract ready.",
        )

    async def launch(self, req: EngineLaunchRequest) -> LaunchedSession:
        raise NotImplementedError("ClearcoteAdapter will be enabled in Phase 2 (v0.2).")

    async def stop(self, session: LaunchedSession) -> None:
        return None


class EngineRegistry:
    def __init__(self) -> None:
        self._adapters: dict[str, EngineAdapter] = {}

    def register(self, adapter: EngineAdapter) -> None:
        self._adapters[adapter.name] = adapter

    def get(self, name: str) -> EngineAdapter:
        if name not in self._adapters:
            raise KeyError(f"Unknown browser engine adapter '{name}'")
        return self._adapters[name]

    def list_statuses(self) -> list[EngineStatus]:
        return [adapter.status() for adapter in self._adapters.values()]


def default_registry() -> EngineRegistry:
    reg = EngineRegistry()
    reg.register(CamoucatAdapter())
    reg.register(ClearcotePlannedAdapter())
    return reg
