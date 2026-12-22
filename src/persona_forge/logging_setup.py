from __future__ import annotations

import json
import logging
import re
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REDACTED = "[REDACTED]"

_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # URLs with embedded credentials: scheme://user:pass@host
    (re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://[^:\s/@]+:)([^@\s]+)(@)"), r"\1" + REDACTED + r"\3"),
    # Authorization / Proxy-Authorization headers
    (re.compile(r'(?i)(proxy-authorization|authorization)(\s*[:=]\s*)(basic|bearer)?(\s*)([^\s,;\"\'\r\n]+)'), r"\1\2\3\4" + REDACTED),
    # Cookie / Set-Cookie headers
    (re.compile(r"(?i)(set-cookie|cookie)(\s*[:=]\s*)([^\r\n]+)"), r"\1\2" + REDACTED),
    # JSON or key=value secrets
    (re.compile(r'(?i)("?(?:password|passwd|proxy_password|api_token|token|secret|cookie|cookies|authorization)"?\s*[:=]\s*"?)([^"\s,;}\]]+)'), r"\1" + REDACTED),
]


class SecretRegistry:
    """Thread-safe registry of exact runtime secrets that must never appear in logs."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._secrets: set[str] = set()

    def register(self, value: str | None) -> None:
        if value and len(value) >= 3:
            with self._lock:
                self._secrets.add(value)

    def clear(self) -> None:
        with self._lock:
            self._secrets.clear()

    def scrub(self, text: str) -> str:
        if not text:
            return text
        out = text
        with self._lock:
            secrets = sorted(self._secrets, key=len, reverse=True)
        for secret in secrets:
            if secret in out:
                out = out.replace(secret, REDACTED)
        for pattern, repl in _PATTERNS:
            out = pattern.sub(repl, out)
        return out


secret_registry = SecretRegistry()


def scrub_value(val: Any) -> Any:
    if isinstance(val, str):
        return secret_registry.scrub(val)
    if isinstance(val, dict):
        result: dict[str, Any] = {}
        for k, v in val.items():
            kl = str(k).lower()
            if any(s in kl for s in ("password", "passwd", "token", "secret", "cookie", "authorization")):
                result[k] = REDACTED
            else:
                result[k] = scrub_value(v)
        return result
    if isinstance(val, (list, tuple)):
        return [scrub_value(x) for x in val]
    return val


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if record.name == "uvicorn.access" and isinstance(record.args, tuple):
            record.args = tuple(secret_registry.scrub(a) if isinstance(a, str) else a for a in record.args)
        else:
            try:
                rendered = record.getMessage()
            except Exception:
                rendered = str(record.msg)
            record.msg = secret_registry.scrub(rendered)
            record.args = ()
        if record.exc_text:
            record.exc_text = secret_registry.scrub(record.exc_text)
        return True


class JsonLineFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": secret_registry.scrub(record.getMessage()),
        }
        if record.exc_info:
            payload["exception"] = secret_registry.scrub(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(log_file: Path, level: int = logging.INFO) -> logging.Logger:
    log_file.parent.mkdir(parents=True, exist_ok=True)
    redactor = RedactingFilter()
    formatter = JsonLineFormatter()

    logger = logging.getLogger("persona_forge")
    logger.setLevel(level)
    logger.propagate = False

    for h in list(logger.handlers):
        logger.removeHandler(h)
        try:
            h.close()
        except Exception:
            pass

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)
    file_handler.addFilter(redactor)

    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(level)
    stream_handler.setFormatter(formatter)
    stream_handler.addFilter(redactor)

    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)

    for name in ("uvicorn", "uvicorn.access", "uvicorn.error"):
        ul = logging.getLogger(name)
        ul.addFilter(redactor)

    return logger
