from __future__ import annotations

import hmac
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from persona_forge import __version__
from persona_forge.audit.page import AUDIT_HTML, AUDIT_IFRAME_HTML, AUDIT_WORKER_JS
from persona_forge.config import AppConfig, is_loopback_host
from persona_forge.display.server_mode import server_mode_capabilities
from persona_forge.manager import ConcurrencyLimitError, LaunchBlockedError, ProfileManager
from persona_forge.models import (
    AuditRunRequest,
    CookieFormat,
    CookieImportRequest,
    LaunchRequest,
    ProfileCreateRequest,
    ProfileUpdateRequest,
    SeedGenerateRequest,
)

logger = logging.getLogger("persona_forge.api")
STATIC_DIR = Path(__file__).parent / "static"


def create_app(config: AppConfig) -> FastAPI:
    config.validate_network_security()
    manager = ProfileManager(config=config)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        logger.info(
            "persona-forge v%s listening on %s:%d (token_auth=%s)",
            __version__,
            config.host,
            config.port,
            bool(config.api_token),
        )
        try:
            yield
        finally:
            await manager.shutdown()

    app = FastAPI(
        title="persona-forge",
        version=__version__,
        description="Consistency-first open-source fingerprint browser orchestration platform",
        lifespan=lifespan,
    )
    app.state.manager = manager
    app.state.config = config

    @app.middleware("http")
    async def token_auth_middleware(request: Request, call_next):
        if config.api_token and request.url.path.startswith("/api/") and request.url.path not in ("/api/health", "/api/audit/page"):
            auth_header = request.headers.get("authorization", "")
            token_header = request.headers.get("x-api-token", "")
            presented = ""
            if auth_header.lower().startswith("bearer "):
                presented = auth_header[7:].strip()
            elif token_header:
                presented = token_header.strip()
            if not presented or not hmac.compare_digest(presented, config.api_token):
                return JSONResponse(status_code=401, content={"detail": "Unauthorized: valid API token required"})
        return await call_next(request)

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    async def index():
        return FileResponse(str(STATIC_DIR / "index.html"))

    # Built-in reproducible local audit page + Worker/iframe endpoints
    @app.get("/audit", include_in_schema=False)
    @app.get("/api/audit/page", include_in_schema=False)
    async def audit_page():
        return HTMLResponse(AUDIT_HTML)

    @app.get("/audit/frame", include_in_schema=False)
    async def audit_frame():
        return HTMLResponse(AUDIT_IFRAME_HTML)

    @app.get("/audit/worker.js", include_in_schema=False)
    async def audit_worker():
        return PlainTextResponse(AUDIT_WORKER_JS, media_type="application/javascript")

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "version": __version__,
            "host": config.host,
            "port": config.port,
            "loopback_only": is_loopback_host(config.host),
            "token_required": bool(config.api_token),
            "server_mode": server_mode_capabilities(),
            "max_concurrent_profiles": config.max_concurrent_profiles,
            "running_count": manager.running_count,
        }

    @app.get("/api/engines")
    async def list_engines() -> dict[str, Any]:
        return {"engines": [e.to_dict() for e in manager.registry.list_statuses()]}

    @app.post("/api/profiles/preview-seed")
    async def preview_seed(req: SeedGenerateRequest) -> dict[str, Any]:
        identity_dict, report = manager.preview_seed(req)
        return {"identity": identity_dict, "validation": report.model_dump(mode="json")}

    @app.get("/api/profiles")
    async def list_profiles() -> dict[str, Any]:
        profiles = manager.list_profiles()
        return {"profiles": [p.model_dump(mode="json") for p in profiles]}

    @app.post("/api/profiles", status_code=201)
    async def create_profile(req: ProfileCreateRequest) -> dict[str, Any]:
        rec = manager.create_profile(req)
        return {
            "profile": rec.model_dump(mode="json"),
            "identity_yaml": manager.get_identity_yaml(rec.id),
        }

    @app.get("/api/profiles/{profile_id}")
    async def get_profile(profile_id: str) -> dict[str, Any]:
        rec = manager.get_profile(profile_id)
        if rec is None:
            raise HTTPException(status_code=404, detail="Profile not found")
        return {
            "profile": rec.model_dump(mode="json"),
            "identity_yaml": manager.get_identity_yaml(rec.id),
            "latest_audit": manager.get_latest_audit(profile_id),
        }

    @app.put("/api/profiles/{profile_id}")
    async def update_profile(profile_id: str, req: ProfileUpdateRequest) -> dict[str, Any]:
        try:
            rec = manager.update_profile(profile_id, req)
        except KeyError:
            raise HTTPException(status_code=404, detail="Profile not found")
        return {
            "profile": rec.model_dump(mode="json"),
            "identity_yaml": manager.get_identity_yaml(rec.id),
        }

    @app.delete("/api/profiles/{profile_id}")
    async def delete_profile(profile_id: str) -> dict[str, Any]:
        deleted = await manager.delete_profile(profile_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Profile not found")
        return {"deleted": True, "profile_id": profile_id}

    @app.post("/api/profiles/{profile_id}/validate")
    async def validate_profile(profile_id: str) -> dict[str, Any]:
        try:
            report = manager.validate_profile(profile_id)
        except KeyError:
            raise HTTPException(status_code=404, detail="Profile not found")
        return {"validation": report.model_dump(mode="json")}

    @app.post("/api/profiles/{profile_id}/probe-proxy")
    async def probe_proxy(profile_id: str) -> dict[str, Any]:
        try:
            geoip = await manager.probe_proxy(profile_id)
        except KeyError:
            raise HTTPException(status_code=404, detail="Profile not found")
        rec = manager.get_profile(profile_id)
        return {
            "geoip": geoip.model_dump(mode="json"),
            "validation": rec.validation.model_dump(mode="json") if rec and rec.validation else None,
        }

    @app.post("/api/profiles/{profile_id}/launch")
    async def launch_profile(profile_id: str, req: LaunchRequest | None = None) -> dict[str, Any]:
        body = req or LaunchRequest()
        try:
            rec = await manager.launch_profile(
                profile_id,
                headless=body.headless,
                mode=body.mode,
                start_url=body.start_url,
            )
        except KeyError:
            raise HTTPException(status_code=404, detail="Profile not found")
        except ConcurrencyLimitError as exc:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": str(exc),
                    "running_count": exc.running,
                    "max_concurrent_profiles": exc.limit,
                },
            )
        except LaunchBlockedError as exc:
            return JSONResponse(
                status_code=422,
                content={
                    "detail": str(exc),
                    "validation": exc.report.model_dump(mode="json"),
                },
            )
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Launch failed: {type(exc).__name__}: {exc}")
        return {"profile": rec.model_dump(mode="json")}

    @app.post("/api/profiles/{profile_id}/stop")
    async def stop_profile(profile_id: str) -> dict[str, Any]:
        try:
            rec = await manager.stop_profile(profile_id)
        except KeyError:
            raise HTTPException(status_code=404, detail="Profile not found")
        return {"profile": rec.model_dump(mode="json")}

    # Phase 2: Local Audit & JSON Report endpoints
    @app.post("/api/profiles/{profile_id}/audit")
    async def run_profile_audit(profile_id: str, req: AuditRunRequest | None = None) -> dict[str, Any]:
        body = req or AuditRunRequest()
        try:
            report = await manager.run_audit(profile_id, compare_restart=body.compare_restart)
        except KeyError:
            raise HTTPException(status_code=404, detail="Profile not found")
        except LaunchBlockedError as exc:
            return JSONResponse(
                status_code=422,
                content={"detail": str(exc), "validation": exc.report.model_dump(mode="json")},
            )
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Audit failed: {type(exc).__name__}: {exc}")
        return {"audit": report}

    @app.get("/api/profiles/{profile_id}/audits")
    async def list_profile_audits(profile_id: str) -> dict[str, Any]:
        try:
            audits = manager.list_audits(profile_id)
        except KeyError:
            raise HTTPException(status_code=404, detail="Profile not found")
        return {"audits": audits}

    @app.get("/api/profiles/{profile_id}/audits/latest")
    async def latest_profile_audit(profile_id: str) -> dict[str, Any]:
        try:
            audit = manager.get_latest_audit(profile_id)
        except KeyError:
            raise HTTPException(status_code=404, detail="Profile not found")
        if audit is None:
            raise HTTPException(status_code=404, detail="No audit report found for this profile")
        return {"audit": audit}

    # Phase 2: Cookie Import / Export endpoints
    @app.get("/api/profiles/{profile_id}/cookies")
    async def export_profile_cookies(
        profile_id: str,
        format: CookieFormat = Query(default="json"),
    ) -> dict[str, Any]:
        try:
            return await manager.export_cookies(profile_id, fmt=format)
        except KeyError:
            raise HTTPException(status_code=404, detail="Profile not found")

    @app.post("/api/profiles/{profile_id}/cookies/import")
    async def import_profile_cookies(profile_id: str, req: CookieImportRequest) -> dict[str, Any]:
        try:
            return await manager.import_cookies(profile_id, fmt=req.format, data=req.data)
        except KeyError:
            raise HTTPException(status_code=404, detail="Profile not found")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    return app
