from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from persona_forge.models import IdentitySpec


@dataclass(frozen=True)
class EngineStatus:
    name: str
    display_name: str
    browser_family: str
    license_name: str
    supported_arches: tuple[str, ...]
    available: bool
    installed_path: str | None = None
    version: str | None = None
    arch: str | None = None
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "display_name": self.display_name,
            "browser_family": self.browser_family,
            "license_name": self.license_name,
            "supported_arches": list(self.supported_arches),
            "available": self.available,
            "installed_path": self.installed_path,
            "version": self.version,
            "arch": self.arch,
            "note": self.note,
        }


@dataclass(frozen=True)
class EngineLaunchRequest:
    profile_id: str
    identity: IdentitySpec
    user_data_dir: Path
    headless: bool = True
    relay_url: str | None = None
    start_url: str | None = None
    display: str | None = None


@dataclass
class LaunchedSession:
    profile_id: str
    engine_name: str
    headless: bool
    context: Any
    handle: Any
    relay_url: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class EngineAdapter(ABC):
    name: str
    display_name: str
    browser_family: str
    license_name: str
    supported_arches: tuple[str, ...]

    @abstractmethod
    def status(self) -> EngineStatus:
        """Return availability and installation metadata for this browser engine."""

    def install(self) -> EngineStatus:
        """Optional binary installer helper for this engine."""
        raise NotImplementedError(f"Automated install is not implemented for '{self.name}'.")

    @abstractmethod
    async def launch(self, req: EngineLaunchRequest) -> LaunchedSession:
        """Launch an isolated browser session applying the declarative IdentitySpec."""

    @abstractmethod
    async def stop(self, session: LaunchedSession) -> None:
        """Gracefully close a running browser session."""
