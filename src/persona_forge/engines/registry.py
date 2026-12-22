from __future__ import annotations

from persona_forge.engines.base import EngineAdapter, EngineLaunchRequest, EngineStatus, LaunchedSession
from persona_forge.engines.camoucat_adapter import CamoucatAdapter
from persona_forge.engines.clearcote_adapter import ClearcoteAdapter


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
    reg.register(ClearcoteAdapter())
    return reg
