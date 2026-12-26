from __future__ import annotations

import asyncio
import hashlib
import hmac
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Mapping

import httpx
import websockets
from fastapi import FastAPI, HTTPException, Query, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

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
SESSION_COOKIE_NAME = "pf_session"
_AUTH_EXEMPT_PATHS = {
    "/api/health",
    "/api/audit/page",
    "/api/auth/session",
    "/api/auth/logout",
}


class AuthSessionRequest(BaseModel):
    token: str


def _session_cookie_value(api_token: str) -> str:
    return hmac.new(
        api_token.encode("utf-8"),
        b"persona-forge-session-v1",
        hashlib.sha256,
    ).hexdigest()


def _is_authorized(
    headers: Mapping[str, str],
    cookies: Mapping[str, str],
    api_token: str | None,
) -> bool:
    if not api_token:
        return True
    auth_header = headers.get("authorization", "")
    token_header = headers.get("x-api-token", "")
    presented = ""
    if auth_header.lower().startswith("bearer "):
        presented = auth_header[7:].strip()
    elif token_header:
        presented = token_header.strip()
    if presented and hmac.compare_digest(presented, api_token):
        return True
    cookie_val = cookies.get(SESSION_COOKIE_NAME, "")
    if cookie_val and hmac.compare_digest(cookie_val, _session_cookie_value(api_token)):
        return True
    return False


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
        path = request.url.path
        protected = (
            (path.startswith("/api/") and path not in _AUTH_EXEMPT_PATHS)
            or path.startswith("/remote/")
        )
        if config.api_token and protected:
            if not _is_authorized(request.headers, request.cookies, config.api_token):
                return JSONResponse(status_code=401, content={"detail": "Unauthorized: valid API token required"})
        return await call_next(request)

    @app.middleware("http")
    async def ui_cache_headers(request: Request, call_next):
        response = await call_next(request)
        path = request.url.path
        if path == "/" or path.startswith("/static/"):
            # Force revalidation so browsers and CDN edges never serve a stale Web UI build.
            response.headers["Cache-Control"] = "no-cache, must-revalidate"
        return response

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    async def index():
        return FileResponse(
            str(STATIC_DIR / "index.html"),
            headers={"Cache-Control": "no-cache, must-revalidate"},
        )

    @app.post("/api/auth/session")
    async def create_auth_session(req: AuthSessionRequest, request: Request, response: Response) -> dict[str, Any]:
        if not config.api_token:
            return {"authenticated": True, "token_required": False}
        if not req.token or not hmac.compare_digest(req.token.strip(), config.api_token):
            raise HTTPException(status_code=401, detail="Invalid API token")
        forwarded_proto = request.headers.get("x-forwarded-proto", "").lower()
        is_https = request.url.scheme == "https" or forwarded_proto == "https"
        response.set_cookie(
            key=SESSION_COOKIE_NAME,
            value=_session_cookie_value(config.api_token),
            httponly=True,
            samesite="lax",
            secure=is_https,
            path="/",
            max_age=60 * 60 * 24 * 7,
        )
        return {"authenticated": True, "token_required": True}

    @app.post("/api/auth/logout")
    async def clear_auth_session(response: Response) -> dict[str, Any]:
        response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
        return {"authenticated": False}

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

    # Authenticated noVNC reverse proxy (HTTP assets + WebSocket) over port 8787
    @app.websocket("/remote/{profile_id}/websockify")
    async def remote_websockify_proxy(websocket: WebSocket, profile_id: str) -> None:
        if not _is_authorized(websocket.headers, websocket.cookies, config.api_token):
            await websocket.close(code=1008, reason="Unauthorized")
            return
        active = manager.get_active_runtime(profile_id)
        if active is None or active.display_session is None:
            await websocket.close(code=1008, reason="Remote display session not running")
            return

        novnc_port = active.display_session.novnc_port
        requested_protos = [
            p.strip()
            for p in websocket.headers.get("sec-websocket-protocol", "").split(",")
            if p.strip()
        ]
        chosen_proto = "binary" if "binary" in requested_protos else (requested_protos[0] if requested_protos else None)
        await websocket.accept(subprotocol=chosen_proto)

        upstream_url = f"ws://127.0.0.1:{novnc_port}/websockify"
        upstream_protos = [chosen_proto] if chosen_proto else None
        try:
            async with websockets.connect(
                upstream_url,
                subprotocols=upstream_protos,
                max_size=None,
                open_timeout=10,
            ) as upstream:

                async def client_to_upstream() -> None:
                    try:
                        while True:
                            msg = await websocket.receive()
                            msg_type = msg.get("type")
                            if msg_type == "websocket.disconnect":
                                break
                            if msg.get("bytes") is not None:
                                await upstream.send(msg["bytes"])
                            elif msg.get("text") is not None:
                                await upstream.send(msg["text"])
                    except WebSocketDisconnect:
                        pass

                async def upstream_to_client() -> None:
                    try:
                        async for data in upstream:
                            if isinstance(data, bytes):
                                await websocket.send_bytes(data)
                            else:
                                await websocket.send_text(data)
                    except websockets.ConnectionClosed:
                        pass

                t1 = asyncio.create_task(client_to_upstream())
                t2 = asyncio.create_task(upstream_to_client())
                done, pending = await asyncio.wait({t1, t2}, return_when=asyncio.FIRST_COMPLETED)
                for task in pending:
                    task.cancel()
                for task in done:
                    task.exception() if not task.cancelled() else None
        except Exception as exc:
            logger.debug("Remote websockify proxy closed for profile=%s: %s", profile_id, type(exc).__name__)
        finally:
            try:
                await websocket.close()
            except Exception:
                pass

    @app.get("/remote/{profile_id}/{asset_path:path}", include_in_schema=False)
    async def remote_http_proxy(profile_id: str, asset_path: str, request: Request) -> Response:
        if ".." in Path(asset_path).parts:
            raise HTTPException(status_code=400, detail="Invalid asset path")
        active = manager.get_active_runtime(profile_id)
        if active is None or active.display_session is None:
            raise HTTPException(status_code=404, detail="Remote display session not running")

        novnc_port = active.display_session.novnc_port
        rel = asset_path or "vnc.html"
        upstream_url = f"http://127.0.0.1:{novnc_port}/{rel}"
        if request.url.query:
            upstream_url = f"{upstream_url}?{request.url.query}"

        async with httpx.AsyncClient(timeout=15.0, trust_env=False) as client:
            upstream_resp = await client.get(upstream_url)

        content_type = upstream_resp.headers.get("content-type", "application/octet-stream")
        return Response(
            content=upstream_resp.content,
            status_code=upstream_resp.status_code,
            media_type=content_type.split(";")[0].strip(),
            headers={"Cache-Control": "no-store"},
        )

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
