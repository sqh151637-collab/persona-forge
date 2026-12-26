from __future__ import annotations

import asyncio
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace

import websockets
from fastapi.testclient import TestClient

from persona_forge.api.app import create_app
from persona_forge.config import AppConfig


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_remote_proxy_auth_http_and_websocket(tmp_path: Path):
    # 1. Start a tiny loopback HTTP server simulating noVNC static assets
    http_port = _free_port()

    class _MockNoVNC(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/vnc.html"):
                body = b"<html><title>noVNC Mock</title></html>"
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, format, *args):
            return

    httpd = HTTPServer(("127.0.0.1", http_port), _MockNoVNC)
    http_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    http_thread.start()

    # 2. Start a tiny loopback WebSocket echo server simulating websockify
    ws_port = _free_port()
    ws_ready = threading.Event()
    ws_stop_loop: dict[str, object] = {}

    def _run_ws():
        async def _echo(ws):
            async for msg in ws:
                await ws.send(msg)

        async def _main():
            stop_evt = asyncio.Event()
            ws_stop_loop["loop"] = asyncio.get_running_loop()
            ws_stop_loop["stop"] = stop_evt
            async with websockets.serve(_echo, "127.0.0.1", ws_port, subprotocols=["binary"]):
                ws_ready.set()
                await stop_evt.wait()

        asyncio.run(_main())

    ws_thread = threading.Thread(target=_run_ws, daemon=True)
    ws_thread.start()
    assert ws_ready.wait(timeout=5)

    try:
        token = "test-secret-token-phase4"
        cfg = AppConfig(
            data_dir=tmp_path / "remote-proxy-data",
            host="0.0.0.0",
            port=8899,
            api_token=token,
        )
        app = create_app(cfg)
        mgr = app.state.manager

        # Inject a mock active server-mode display session pointing at our loopback HTTP server
        mgr._active["pf-http"] = SimpleNamespace(
            display_session=SimpleNamespace(novnc_port=http_port)
        )
        mgr._active["pf-ws"] = SimpleNamespace(
            display_session=SimpleNamespace(novnc_port=ws_port)
        )

        with TestClient(app) as client:
            # Unauthenticated requests must be rejected with 401
            assert client.get("/remote/pf-http/vnc.html").status_code == 401
            assert client.get("/api/profiles").status_code == 401

            # Wrong token to /api/auth/session must return 401
            assert client.post("/api/auth/session", json={"token": "wrong"}).status_code == 401

            # Valid Bearer token works on /remote/{id}/vnc.html
            r_bearer = client.get(
                "/remote/pf-http/vnc.html",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert r_bearer.status_code == 200
            assert "noVNC Mock" in r_bearer.text

            # Path traversal rejected
            assert client.get(
                "/remote/pf-http/../etc/passwd",
                headers={"Authorization": f"Bearer {token}"},
            ).status_code in (400, 404)

            # Unauthenticated WebSocket rejected (closed before accept)
            try:
                with client.websocket_connect("/remote/pf-ws/websockify"):
                    raise AssertionError("Expected unauthenticated websocket to be rejected")
            except Exception:
                pass

            # Valid token to /api/auth/session sets HttpOnly cookie and unlocks both API & /remote/*
            r_login = client.post("/api/auth/session", json={"token": token})
            assert r_login.status_code == 200
            assert "pf_session=" in r_login.headers.get("set-cookie", "")
            assert "httponly" in r_login.headers.get("set-cookie", "").lower()

            # Cookie-authenticated HTTP requests succeed without Authorization header
            assert client.get("/api/profiles").status_code == 200
            r_cookie = client.get("/remote/pf-http/vnc.html")
            assert r_cookie.status_code == 200
            assert "noVNC Mock" in r_cookie.text

            # Cookie-authenticated WebSocket relays binary frames bidirectionally
            with client.websocket_connect("/remote/pf-ws/websockify", subprotocols=["binary"]) as ws:
                ws.send_bytes(b"RFB 003.008\n")
                assert ws.receive_bytes() == b"RFB 003.008\n"

            # Logout clears session cookie -> back to 401
            assert client.post("/api/auth/logout").status_code == 200
            assert client.get("/remote/pf-http/vnc.html").status_code == 401
    finally:
        httpd.shutdown()
        httpd.server_close()
        if "loop" in ws_stop_loop:
            ws_stop_loop["loop"].call_soon_threadsafe(ws_stop_loop["stop"].set)
        ws_thread.join(timeout=3)
