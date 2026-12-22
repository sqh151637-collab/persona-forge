from __future__ import annotations

import asyncio
import base64
from pathlib import Path
from urllib.parse import urlsplit

from persona_forge.config import AppConfig
from persona_forge.engines.clearcote_adapter import ClearcoteAdapter, resolve_clearcote_release
from persona_forge.manager import ProfileManager
from persona_forge.models import ProfileCreateRequest, ProxyConfigInput


def test_clearcote_arch_resolution_x64_and_arm64():
    x64 = resolve_clearcote_release(system="Linux", machine="x86_64")
    assert x64["platform_key"] == "linux"
    assert "linux-x64" in x64["asset"]

    arm64 = resolve_clearcote_release(system="Linux", machine="aarch64")
    assert arm64["platform_key"] == "linux-arm64"
    assert "linux-arm64" in arm64["asset"]

    arm64_alt = resolve_clearcote_release(system="Linux", machine="arm64")
    assert arm64_alt["platform_key"] == "linux-arm64"


async def _start_mock_proxy_and_target(expected_user: str, expected_pass: str):
    expected_auth = "Basic " + base64.b64encode(f"{expected_user}:{expected_pass}".encode()).decode()

    async def target_handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        try:
            await reader.readuntil(b"\r\n\r\n")
        except Exception:
            pass
        body = b"<!doctype html><html><body>CLEARCOTE_TARGET_OK</body></html>"
        writer.write(
            b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: "
            + str(len(body)).encode()
            + b"\r\nConnection: close\r\n\r\n"
            + body
        )
        await writer.drain()
        writer.close()
        await writer.wait_closed()

    t_srv = await asyncio.start_server(target_handler, "127.0.0.1", 0)
    t_port = t_srv.sockets[0].getsockname()[1]

    async def proxy_handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        try:
            raw = await reader.readuntil(b"\r\n\r\n")
            lines = raw.decode("latin-1").split("\r\n")
            method, target, _ = lines[0].split(" ", 2)
            auth = None
            for line in lines[1:]:
                if line.lower().startswith("proxy-authorization:"):
                    auth = line.split(":", 1)[1].strip()
            if auth != expected_auth:
                writer.write(b"HTTP/1.1 407 Proxy Auth Required\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                await writer.drain()
                return
            parsed = urlsplit(target)
            dr, dw = await asyncio.open_connection(parsed.hostname, parsed.port or 80)
            path = parsed.path or "/"
            dw.write(f"{method} {path} HTTP/1.1\r\nHost: {parsed.netloc}\r\nConnection: close\r\n\r\n".encode())
            await dw.drain()
            resp = await dr.read()
            dw.close()
            await dw.wait_closed()
            head, sep, body = resp.partition(b"\r\n\r\n")
            head += b"\r\nX-Mock-Proxy-Id: clearcote-proxy-1"
            writer.write(head + sep + body)
            await writer.drain()
        finally:
            writer.close()
            await writer.wait_closed()

    p_srv = await asyncio.start_server(proxy_handler, "127.0.0.1", 0)
    p_port = p_srv.sockets[0].getsockname()[1]
    return t_srv, t_port, p_srv, p_port


def test_clearcote_real_launch_proxy_and_fingerprint(tmp_path: Path):
    adapter = ClearcoteAdapter()
    st = adapter.status()
    assert st.available is True, f"Clearcote binary expected to be installed: {st.note}"

    async def _run():
        pw = "ClearcoteProxySecret_5544"
        t_srv, t_port, p_srv, p_port = await _start_mock_proxy_and_target("cc_user", pw)
        cfg = AppConfig(data_dir=tmp_path / "cc-data", host="127.0.0.1", port=8891)
        mgr = ProfileManager(config=cfg)
        try:
            prof = mgr.create_profile(
                ProfileCreateRequest(
                    name="clearcote-win-01",
                    seed="clearcote-seed-001",
                    os="windows",
                    engine="clearcote",
                    timezone="America/New_York",
                    locale="en-US",
                    proxy=ProxyConfigInput(
                        enabled=True,
                        scheme="http",
                        host="127.0.0.1",
                        port=p_port,
                        username="cc_user",
                        password=pw,
                    ),
                )
            )
            assert prof.validation is not None and prof.validation.can_launch is True
            launched = await mgr.launch_profile(prof.id, headless=True)
            assert launched.runtime.status == "running"
            assert launched.runtime.relay_port is not None

            page = mgr.get_active_runtime(prof.id).session.context.pages[0]
            resp = await page.goto(f"http://127.0.0.1:{t_port}/")
            assert resp is not None and resp.status == 200
            assert resp.headers.get("x-mock-proxy-id") == "clearcote-proxy-1"

            fp = await page.evaluate(
                """() => ({
                    ua: navigator.userAgent,
                    cores: navigator.hardwareConcurrency,
                    tz: Intl.DateTimeFormat().resolvedOptions().timeZone,
                    sw: screen.width,
                    sh: screen.height
                })"""
            )
            assert "Chrome/" in fp["ua"]
            assert fp["tz"] == "America/New_York"
            assert fp["sw"] == prof.identity.screen.width
            assert fp["sh"] == prof.identity.screen.height
        finally:
            await mgr.shutdown()
            p_srv.close()
            await p_srv.wait_closed()
            t_srv.close()
            await t_srv.wait_closed()

        assert pw not in cfg.log_file.read_text(encoding="utf-8")

    asyncio.run(_run())
