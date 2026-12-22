from __future__ import annotations

import asyncio
import base64
from urllib.parse import urlsplit

import httpx
import pytest

from persona_forge.proxy.relay import LocalProxyRelay, UpstreamProxy


async def _start_target_server():
    hits = {"count": 0}

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        hits["count"] += 1
        try:
            await reader.readuntil(b"\r\n\r\n")
        except Exception:
            pass
        body = b"TARGET_OK"
        writer.write(
            b"HTTP/1.1 200 OK\r\nContent-Length: " + str(len(body)).encode() + b"\r\nConnection: close\r\n\r\n" + body
        )
        await writer.drain()
        writer.close()
        await writer.wait_closed()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    return server, port, hits


async def _start_mock_http_proxy(expected_user: str, expected_pass: str, proxy_tag: str):
    expected_auth = "Basic " + base64.b64encode(f"{expected_user}:{expected_pass}".encode()).decode()

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        try:
            raw = await reader.readuntil(b"\r\n\r\n")
            lines = raw.decode("latin-1").split("\r\n")
            method, target, version = lines[0].split(" ", 2)
            headers = {}
            for line in lines[1:]:
                if ":" in line:
                    k, v = line.split(":", 1)
                    headers[k.strip().lower()] = v.strip()
            if headers.get("proxy-authorization") != expected_auth:
                writer.write(b"HTTP/1.1 407 Proxy Auth Required\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                await writer.drain()
                return

            parsed = urlsplit(target)
            dst_r, dst_w = await asyncio.open_connection(parsed.hostname, parsed.port or 80)
            path = parsed.path or "/"
            if parsed.query:
                path += "?" + parsed.query
            dst_w.write(f"{method} {path} HTTP/1.1\r\nHost: {parsed.netloc}\r\nConnection: close\r\n\r\n".encode())
            await dst_w.drain()
            resp = await dst_r.read()
            dst_w.close()
            await dst_w.wait_closed()
            # Inject mock proxy identifier header
            head, sep, body = resp.partition(b"\r\n\r\n")
            head += f"\r\nX-Mock-Proxy-Id: {proxy_tag}".encode()
            writer.write(head + sep + body)
            await writer.drain()
        finally:
            writer.close()
            await writer.wait_closed()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    return server, port


def test_http_relay_auth_and_fail_closed():
    async def _run():
        target_srv, target_port, target_hits = await _start_target_server()
        proxy_srv, proxy_port = await _start_mock_http_proxy("u1", "SecretPass_Relay_01", "proxy-alpha")

        relay = LocalProxyRelay(
            upstream=UpstreamProxy("http", "127.0.0.1", proxy_port, "u1", "SecretPass_Relay_01"),
            profile_id="pf-test",
            connect_timeout=2.0,
        )
        await relay.start()
        try:
            async with httpx.AsyncClient(proxy=relay.local_url, trust_env=False, timeout=5.0) as client:
                r = await client.get(f"http://127.0.0.1:{target_port}/ping")
                assert r.status_code == 200
                assert r.text == "TARGET_OK"
                assert r.headers.get("x-mock-proxy-id") == "proxy-alpha"
                assert target_hits["count"] == 1

            # Disconnect upstream proxy -> relay MUST fail closed (502) and NOT hit target directly!
            proxy_srv.close()
            await proxy_srv.wait_closed()

            async with httpx.AsyncClient(proxy=relay.local_url, trust_env=False, timeout=5.0) as client:
                r2 = await client.get(f"http://127.0.0.1:{target_port}/ping")
                assert r2.status_code == 502
                assert target_hits["count"] == 1  # Zero direct hits!
        finally:
            await relay.stop()
            target_srv.close()
            await target_srv.wait_closed()

    asyncio.run(_run())
