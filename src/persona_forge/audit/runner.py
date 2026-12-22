from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from persona_forge.audit.page import AUDIT_HTML, AUDIT_IFRAME_HTML, AUDIT_WORKER_JS


class LocalAuditServer:
    """Lightweight ephemeral 127.0.0.1 HTTP server serving /audit, /audit/frame, and /audit/worker.js."""

    def __init__(self) -> None:
        self._server: asyncio.AbstractServer | None = None
        self.port: int | None = None

    @property
    def base_url(self) -> str:
        if self.port is None:
            raise RuntimeError("LocalAuditServer not started")
        return f"http://127.0.0.1:{self.port}"

    async def start(self) -> str:
        self._server = await asyncio.start_server(self._handle, "127.0.0.1", 0)
        self.port = int(self._server.sockets[0].getsockname()[1])
        return f"{self.base_url}/audit"

    async def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
            self.port = None

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            raw = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=5.0)
            req_line = raw.decode("latin-1").split("\r\n", 1)[0]
            parts = req_line.split(" ")
            path = parts[1].split("?", 1)[0] if len(parts) >= 2 else "/audit"

            if path == "/audit/worker.js":
                body = AUDIT_WORKER_JS.encode("utf-8")
                ctype = "application/javascript; charset=utf-8"
                status = "200 OK"
            elif path == "/audit/frame":
                body = AUDIT_IFRAME_HTML.encode("utf-8")
                ctype = "text/html; charset=utf-8"
                status = "200 OK"
            elif path in ("/", "/audit", "/api/audit/page"):
                body = AUDIT_HTML.encode("utf-8")
                ctype = "text/html; charset=utf-8"
                status = "200 OK"
            else:
                body = b"Not Found"
                ctype = "text/plain"
                status = "404 Not Found"

            resp = (
                f"HTTP/1.1 {status}\r\n"
                f"Content-Type: {ctype}\r\n"
                f"Content-Length: {len(body)}\r\n"
                f"Cache-Control: no-store\r\n"
                f"Connection: close\r\n\r\n"
            ).encode("ascii") + body
            writer.write(resp)
            await writer.drain()
        except Exception:
            pass
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass


def _extract_core_stability_fields(report: dict[str, Any]) -> dict[str, Any]:
    nav = report.get("navigator") or {}
    scr = report.get("screen") or {}
    wgl = report.get("webgl") or {}
    intl = report.get("intl") or {}
    cvs = report.get("canvas") or {}
    aud = report.get("audio") or {}
    return {
        "navigator.userAgent": nav.get("userAgent"),
        "navigator.platform": nav.get("platform"),
        "navigator.hardwareConcurrency": nav.get("hardwareConcurrency"),
        "screen.width": scr.get("width"),
        "screen.height": scr.get("height"),
        "webgl.unmaskedVendor": wgl.get("unmaskedVendor"),
        "webgl.unmaskedRenderer": wgl.get("unmaskedRenderer"),
        "intl.timeZone": intl.get("timeZone"),
        "audio.hash": aud.get("hash"),
    }


def compare_audit_reports(baseline: dict[str, Any] | None, current: dict[str, Any]) -> dict[str, Any]:
    if not baseline:
        return {"has_baseline": False, "stable": True, "changed_fields": []}
    b_core = _extract_core_stability_fields(baseline)
    c_core = _extract_core_stability_fields(current)
    changed: list[dict[str, Any]] = []
    for k, b_val in b_core.items():
        c_val = c_core.get(k)
        if b_val != c_val:
            changed.append({"field": k, "baseline": b_val, "current": c_val})
    info_changes: list[dict[str, Any]] = []
    b_cvs = (baseline.get("canvas") or {}).get("hash")
    c_cvs = (current.get("canvas") or {}).get("hash")
    if b_cvs != c_cvs:
        info_changes.append({"field": "canvas.hash", "baseline": b_cvs, "current": c_cvs, "note": "canvas randomization/noise active"})
    return {
        "has_baseline": True,
        "stable": len(changed) == 0,
        "changed_fields": changed,
        "informational_changes": info_changes,
    }


def save_audit_report(profile_dir: Path, report: dict[str, Any]) -> Path:
    audits_dir = profile_dir / "audits"
    audits_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_file = audits_dir / f"audit_{ts}.json"
    serialized = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    out_file.write_text(serialized, encoding="utf-8")
    (audits_dir / "latest.json").write_text(serialized, encoding="utf-8")
    return out_file


def load_latest_audit_report(profile_dir: Path) -> dict[str, Any] | None:
    latest = profile_dir / "audits" / "latest.json"
    if not latest.exists():
        return None
    return json.loads(latest.read_text(encoding="utf-8"))


def list_audit_reports(profile_dir: Path) -> list[dict[str, Any]]:
    audits_dir = profile_dir / "audits"
    if not audits_dir.exists():
        return []
    items: list[dict[str, Any]] = []
    for f in sorted(audits_dir.glob("audit_*.json"), reverse=True):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            items.append(
                {
                    "filename": f.name,
                    "collected_at": data.get("collected_at"),
                    "engine": data.get("engine"),
                    "worker_matches": (data.get("consistency") or {}).get("worker_matches"),
                    "iframe_matches": (data.get("consistency") or {}).get("iframe_matches"),
                    "stable": (data.get("stability_diff") or {}).get("stable"),
                }
            )
        except Exception:
            continue
    return items
