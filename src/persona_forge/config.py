from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def is_loopback_host(host: str) -> bool:
    return host.strip().lower() in LOOPBACK_HOSTS


@dataclass(frozen=True)
class AppConfig:
    data_dir: Path
    host: str = "127.0.0.1"
    port: int = 8787
    api_token: str | None = None
    max_concurrent_profiles: int = 3

    @property
    def db_path(self) -> Path:
        return self.data_dir / "persona_forge.db"

    @property
    def key_path(self) -> Path:
        return self.data_dir / "master.key"

    @property
    def profiles_dir(self) -> Path:
        return self.data_dir / "profiles"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def log_file(self) -> Path:
        return self.logs_dir / "persona-forge.log"

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.profiles_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)

    def validate_network_security(self) -> None:
        if not is_loopback_host(self.host) and not (self.api_token and self.api_token.strip()):
            raise ValueError(
                f"Refusing to bind to non-loopback host '{self.host}' without an API token. "
                "Provide --token or set PERSONA_FORGE_TOKEN."
            )

    @classmethod
    def from_env(
        cls,
        data_dir: str | Path | None = None,
        host: str | None = None,
        port: int | None = None,
        api_token: str | None = None,
        max_concurrent_profiles: int | None = None,
    ) -> "AppConfig":
        resolved_dir = Path(
            data_dir
            or os.environ.get("PERSONA_FORGE_DATA_DIR")
            or Path.cwd() / "data"
        ).resolve()
        resolved_host = host or os.environ.get("PERSONA_FORGE_HOST") or "127.0.0.1"
        resolved_port = int(port or os.environ.get("PERSONA_FORGE_PORT") or 8787)
        resolved_token = api_token if api_token is not None else os.environ.get("PERSONA_FORGE_TOKEN")
        if resolved_token is not None and not resolved_token.strip():
            resolved_token = None
        resolved_max = int(
            max_concurrent_profiles
            if max_concurrent_profiles is not None
            else (os.environ.get("PERSONA_FORGE_MAX_CONCURRENT") or 3)
        )
        return cls(
            data_dir=resolved_dir,
            host=resolved_host,
            port=resolved_port,
            api_token=resolved_token,
            max_concurrent_profiles=max(1, resolved_max),
        )
