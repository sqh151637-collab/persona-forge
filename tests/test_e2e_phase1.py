from __future__ import annotations

import asyncio
import base64
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from persona_forge.config import AppConfig
from persona_forge.manager import LaunchBlockedError, ProfileManager
from persona_forge.models import ProfileCreateRequest, ProxyConfigInput


async def _start_audit_target_server():
    """Local HTTP target server for cookie isolation, proxy routing, and fail-closed verification."""
    hits: list[str] = []

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        try:
            raw = await reader.readuntil(b"\r\n\r\n")
        except Exception:
            writer.close()
            await writer.wait_closed()
            return
        lines = raw.decode("latin-1").split("\r\n")
        req_line = lines[0].split(" ")
        path = req_line[1] if len(req_line) > 1 else "/"
        headers = {}
        for line in lines[1:]:
            if ":" in line:
                k, v = line.split(":", 1)
                headers[k.strip().lower()] = v.strip()

        hits.append(path)
        parsed = urlsplit(path)
        qs = parse_qs(parsed.query)
        extra_headers = ""

        if parsed.path == "/set-cookie":
            val = qs.get("val", ["none"])[0]
            extra_headers = f"Set-Cookie: pf_session={val}; Path=/\r\n"
            body = json.dumps({"set": val}).encode()
            ctype = "application/json"
        elif parsed.path == "/get-cookie":
            body = json.dumps({"cookie": headers.get("cookie", "")}).encode()
            ctype = "application/json"
        else:
            body = b"<!doctype html><html><body><h1>persona-forge target</h1></body></html>"
            ctype = "text/html; charset=utf-8"

        resp = (
            f"HTTP/1.1 200 OK\r\n"
            f"Content-Type: {ctype}\r\n"
            f"{extra_headers}"
            f"Content-Length: {len(body)}\r\n"
            f"Connection: close\r\n\r\n"
        ).encode("ascii") + body
        writer.write(resp)
        await writer.drain()
        writer.close()
        await writer.wait_closed()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    return server, port, hits


async def _start_mock_upstream_proxy(username: str, password: str, proxy_tag: str):
    expected_auth = "Basic " + base64.b64encode(f"{username}:{password}".encode()).decode()
    served = {"count": 0}

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        try:
            raw = await reader.readuntil(b"\r\n\r\n")
            lines = raw.decode("latin-1").split("\r\n")
            method, target, _ = lines[0].split(" ", 2)
            req_headers = []
            auth_val = None
            for line in lines[1:]:
                if not line:
                    continue
                k, _, v = line.partition(":")
                kl = k.strip().lower()
                if kl == "proxy-authorization":
                    auth_val = v.strip()
                elif not kl.startswith("proxy-"):
                    req_headers.append(line)

            if auth_val != expected_auth:
                writer.write(b"HTTP/1.1 407 Proxy Auth Required\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                await writer.drain()
                return

            served["count"] += 1
            parsed = urlsplit(target)
            dst_r, dst_w = await asyncio.open_connection(parsed.hostname, parsed.port or 80)
            path = parsed.path or "/"
            if parsed.query:
                path += "?" + parsed.query
            out = f"{method} {path} HTTP/1.1\r\n" + "\r\n".join(req_headers) + "\r\nConnection: close\r\n\r\n"
            dst_w.write(out.encode("latin-1"))
            await dst_w.drain()
            resp = await dst_r.read()
            dst_w.close()
            await dst_w.wait_closed()
            head, sep, body = resp.partition(b"\r\n\r\n")
            head += f"\r\nX-Mock-Proxy-Id: {proxy_tag}".encode()
            writer.write(head + sep + body)
            await writer.drain()
        except Exception:
            pass
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    return server, port, served


async def _collect_fingerprint(page) -> dict:
    return await page.evaluate(
        """() => {
            const canvas = document.createElement('canvas');
            const gl = canvas.getContext('webgl');
            const ext = gl ? gl.getExtension('WEBGL_debug_renderer_info') : null;
            return {
                ua: navigator.userAgent,
                platform: navigator.platform,
                cores: navigator.hardwareConcurrency,
                sw: screen.width,
                sh: screen.height,
                tz: Intl.DateTimeFormat().resolvedOptions().timeZone,
                webglVendor: gl && ext ? gl.getParameter(ext.UNMASKED_VENDOR_WEBGL) : null,
                webglRenderer: gl && ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : null,
            };
        }"""
    )


def test_phase1_full_e2e_acceptance(tmp_path: Path):
    """End-to-end acceptance test with 3 real Camoucat browsers, independent proxies,
    cookie isolation, restart fingerprint stability, contradictory identity blocking,
    fail-closed proxy disconnect, and zero-secret log audit."""

    async def _run():
        target_srv, target_port, target_hits = await _start_audit_target_server()
        p1_pw = "ProxyPass_Alpha_9911"
        p2_pw = "ProxyPass_Beta_8822"
        p3_pw = "ProxyPass_Gamma_7733"
        cookie_secret = "SecretSessionCookie_4455"

        px1_srv, px1_port, px1_served = await _start_mock_upstream_proxy("user1", p1_pw, "proxy-1")
        px2_srv, px2_port, px2_served = await _start_mock_upstream_proxy("user2", p2_pw, "proxy-2")
        px3_srv, px3_port, px3_served = await _start_mock_upstream_proxy("user3", p3_pw, "proxy-3")

        cfg = AppConfig(data_dir=tmp_path / "pf-data", host="127.0.0.1", port=8799)
        mgr = ProfileManager(config=cfg)

        try:
            # 1. Create 3 independent profiles with distinct seeds, OSes, and authenticated proxies
            prof1 = mgr.create_profile(
                ProfileCreateRequest(
                    name="profile-alpha",
                    seed="alpha-seed-001",
                    os="windows",
                    timezone="America/New_York",
                    locale="en-US",
                    proxy=ProxyConfigInput(enabled=True, scheme="http", host="127.0.0.1", port=px1_port, username="user1", password=p1_pw),
                )
            )
            prof2 = mgr.create_profile(
                ProfileCreateRequest(
                    name="profile-beta",
                    seed="beta-seed-002",
                    os="macos",
                    timezone="Europe/London",
                    locale="en-GB",
                    proxy=ProxyConfigInput(enabled=True, scheme="http", host="127.0.0.1", port=px2_port, username="user2", password=p2_pw),
                )
            )
            prof3 = mgr.create_profile(
                ProfileCreateRequest(
                    name="profile-gamma",
                    seed="gamma-seed-003",
                    os="linux",
                    timezone="Asia/Tokyo",
                    locale="ja-JP",
                    proxy=ProxyConfigInput(enabled=True, scheme="http", host="127.0.0.1", port=px3_port, username="user3", password=p3_pw),
                )
            )

            # Verify passwords are NOT stored in plaintext in SQLite
            db_bytes = cfg.db_path.read_bytes()
            for pw in (p1_pw, p2_pw, p3_pw):
                assert pw.encode() not in db_bytes

            # 2. Launch all 3 profiles with real Camoucat browsers
            r1 = await mgr.launch_profile(prof1.id, headless=True)
            r2 = await mgr.launch_profile(prof2.id, headless=True)
            r3 = await mgr.launch_profile(prof3.id, headless=True)

            assert r1.runtime.status == "running" and r1.runtime.relay_port
            assert r2.runtime.status == "running" and r2.runtime.relay_port
            assert r3.runtime.status == "running" and r3.runtime.relay_port
            assert len({r1.runtime.relay_port, r2.runtime.relay_port, r3.runtime.relay_port}) == 3

            page1 = mgr.get_active_runtime(prof1.id).session.context.pages[0]
            page2 = mgr.get_active_runtime(prof2.id).session.context.pages[0]
            page3 = mgr.get_active_runtime(prof3.id).session.context.pages[0]

            # 3. Verify independent proxy routing + cookie isolation across the 3 profiles
            base_url = f"http://127.0.0.1:{target_port}"
            resp1 = await page1.goto(f"{base_url}/set-cookie?val={cookie_secret}")
            assert resp1.headers.get("x-mock-proxy-id") == "proxy-1"

            resp1_check = await page1.goto(f"{base_url}/get-cookie")
            data1 = json.loads(await page1.inner_text("body"))
            assert cookie_secret in data1["cookie"]

            resp2_check = await page2.goto(f"{base_url}/get-cookie")
            assert resp2_check.headers.get("x-mock-proxy-id") == "proxy-2"
            data2 = json.loads(await page2.inner_text("body"))
            assert cookie_secret not in data2["cookie"]

            resp3_check = await page3.goto(f"{base_url}/get-cookie")
            assert resp3_check.headers.get("x-mock-proxy-id") == "proxy-3"
            data3 = json.loads(await page3.inner_text("body"))
            assert cookie_secret not in data3["cookie"]

            assert px1_served["count"] >= 2
            assert px2_served["count"] >= 1
            assert px3_served["count"] >= 1

            # 4. Verify fingerprint stability across restart of Profile 1
            fp_before = await _collect_fingerprint(page1)
            await mgr.stop_profile(prof1.id)
            await mgr.launch_profile(prof1.id, headless=True)
            page1_re = mgr.get_active_runtime(prof1.id).session.context.pages[0]
            await page1_re.goto(f"{base_url}/")
            fp_after = await _collect_fingerprint(page1_re)
            assert fp_before == fp_after
            assert fp_after["ua"] == prof1.identity.user_agent
            assert fp_after["platform"] == prof1.identity.platform
            assert fp_after["tz"] == prof1.identity.timezone

            # 5. Verify contradictory identity is blocked pre-launch
            bad_ident = prof2.identity.model_copy(
                update={
                    "platform": "Win32",
                    "fonts": ["Segoe UI"],
                }
            )
            bad_prof = mgr.create_profile(
                ProfileCreateRequest(name="contradictory-profile", identity=bad_ident)
            )
            with pytest.raises(LaunchBlockedError) as exc_info:
                await mgr.launch_profile(bad_prof.id, headless=True)
            blocked_ids = {r.id for r in exc_info.value.report.rules if r.status == "block"}
            assert "R02_UA_PLATFORM_MATCH" in blocked_ids
            assert "R03_OS_FONTS_MATCH" in blocked_ids

            # 6. Disconnect upstream proxy for Profile 2 -> MUST fail closed (no direct hit to target!)
            px2_srv.close()
            await px2_srv.wait_closed()
            hits_before = len(target_hits)
            fail_resp = await page2.goto(f"{base_url}/after-disconnect")
            assert fail_resp.status == 502
            assert len(target_hits) == hits_before  # Zero direct hits!

        finally:
            await mgr.shutdown()
            for srv in (px1_srv, px2_srv, px3_srv, target_srv):
                srv.close()
                await srv.wait_closed()

        # 7. Logs audit: confirm ZERO sensitive strings appear in logs
        log_text = cfg.log_file.read_text(encoding="utf-8")
        for secret in (p1_pw, p2_pw, p3_pw, cookie_secret):
            assert secret not in log_text, f"Sensitive secret leaked into log file!"

    asyncio.run(_run())
