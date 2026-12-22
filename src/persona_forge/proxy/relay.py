from __future__ import annotations

import asyncio
import base64
import logging
import socket
import struct
from dataclasses import dataclass
from urllib.parse import urlsplit

from persona_forge.logging_setup import secret_registry

logger = logging.getLogger("persona_forge.proxy.relay")


@dataclass(frozen=True)
class UpstreamProxy:
    scheme: str  # http | https | socks5 | socks5h
    host: str
    port: int
    username: str | None = None
    password: str | None = None

    def basic_auth_header(self) -> str | None:
        if self.username is None:
            return None
        raw = f"{self.username}:{self.password or ''}".encode("utf-8")
        return "Basic " + base64.b64encode(raw).decode("ascii")


class LocalProxyRelay:
    """Per-profile fail-closed local HTTP/HTTPS proxy relay bound strictly to 127.0.0.1.

    - Browser connects to http://127.0.0.1:<port> with ZERO credentials.
    - Relay authenticates to upstream HTTP/HTTPS/SOCKS5 proxy in memory.
    - Fail-closed: NEVER dials destination host directly; upstream errors yield 502 Bad Gateway.
    """

    def __init__(
        self,
        upstream: UpstreamProxy,
        profile_id: str,
        bind_port: int = 0,
        connect_timeout: float = 10.0,
    ) -> None:
        self.upstream = upstream
        self.profile_id = profile_id
        self.bind_host = "127.0.0.1"
        self._requested_port = bind_port
        self.connect_timeout = connect_timeout
        self._server: asyncio.AbstractServer | None = None
        self.bound_port: int | None = None
        self._active_tasks: set[asyncio.Task[None]] = set()

        if upstream.password:
            secret_registry.register(upstream.password)
        if upstream.username and upstream.password:
            auth = upstream.basic_auth_header()
            if auth:
                secret_registry.register(auth.split(" ", 1)[1])

    @property
    def local_url(self) -> str:
        if self.bound_port is None:
            raise RuntimeError("Relay is not started")
        return f"http://{self.bind_host}:{self.bound_port}"

    async def start(self) -> tuple[str, int]:
        self._server = await asyncio.start_server(
            self._handle_client,
            host=self.bind_host,
            port=self._requested_port,
        )
        sock = self._server.sockets[0]
        self.bound_port = int(sock.getsockname()[1])
        logger.info(
            "Started fail-closed local proxy relay for profile=%s on %s:%d -> upstream %s://%s:%d",
            self.profile_id,
            self.bind_host,
            self.bound_port,
            self.upstream.scheme,
            self.upstream.host,
            self.upstream.port,
        )
        return self.bind_host, self.bound_port

    async def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
        for task in list(self._active_tasks):
            task.cancel()
        if self._active_tasks:
            await asyncio.gather(*self._active_tasks, return_exceptions=True)
        self._active_tasks.clear()
        logger.info("Stopped local proxy relay for profile=%s (port=%s)", self.profile_id, self.bound_port)
        self.bound_port = None

    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        task = asyncio.current_task()
        if task:
            self._active_tasks.add(task)
        try:
            header_bytes = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=15.0)
        except Exception:
            await self._close_writer(writer)
            if task:
                self._active_tasks.discard(task)
            return

        try:
            first_line, *header_lines = header_bytes.decode("latin-1").split("\r\n")
            parts = first_line.split(" ")
            if len(parts) < 3:
                await self._send_error(writer, 400, "Bad Request")
                return
            method, target, version = parts[0].upper(), parts[1], parts[2]

            if self.upstream.scheme in ("socks5", "socks5h"):
                await self._via_socks5(method, target, version, header_lines, reader, writer)
            else:
                await self._via_http_upstream(method, target, version, header_lines, reader, writer)
        except Exception as exc:
            logger.warning(
                "Proxy relay fail-closed for profile=%s (upstream %s:%d): %s",
                self.profile_id,
                self.upstream.host,
                self.upstream.port,
                type(exc).__name__,
            )
            await self._send_error(writer, 502, "Bad Gateway (Upstream Proxy Unavailable - Fail Closed)")
        finally:
            await self._close_writer(writer)
            if task:
                self._active_tasks.discard(task)

    async def _via_http_upstream(
        self,
        method: str,
        target: str,
        version: str,
        header_lines: list[str],
        client_reader: asyncio.StreamReader,
        client_writer: asyncio.StreamWriter,
    ) -> None:
        # Strictly dial ONLY upstream proxy host:port (never target host)
        ssl_ctx = True if self.upstream.scheme == "https" else None
        up_reader, up_writer = await asyncio.wait_for(
            asyncio.open_connection(self.upstream.host, self.upstream.port, ssl=ssl_ctx),
            timeout=self.connect_timeout,
        )
        try:
            filtered = [
                line for line in header_lines
                if line and not line.lower().startswith("proxy-authorization:")
            ]
            auth_hdr = self.upstream.basic_auth_header()
            if auth_hdr:
                filtered.append(f"Proxy-Authorization: {auth_hdr}")

            out_head = f"{method} {target} {version}\r\n" + "\r\n".join(filtered) + "\r\n\r\n"
            up_writer.write(out_head.encode("latin-1"))
            await up_writer.drain()

            if method == "CONNECT":
                up_resp = await asyncio.wait_for(up_reader.readuntil(b"\r\n\r\n"), timeout=self.connect_timeout)
                status_line = up_resp.split(b"\r\n", 1)[0].decode("latin-1", errors="replace")
                if " 200 " not in status_line:
                    await self._send_error(client_writer, 502, "Bad Gateway (Upstream CONNECT Rejected)")
                    return
                client_writer.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                await client_writer.drain()
                await self._pipe_bidirectional(client_reader, client_writer, up_reader, up_writer)
            else:
                await self._pipe_bidirectional(client_reader, client_writer, up_reader, up_writer)
        finally:
            await self._close_writer(up_writer)

    async def _via_socks5(
        self,
        method: str,
        target: str,
        version: str,
        header_lines: list[str],
        client_reader: asyncio.StreamReader,
        client_writer: asyncio.StreamWriter,
    ) -> None:
        if method == "CONNECT":
            dst_host, dst_port_str = target.rsplit(":", 1)
            dst_port = int(dst_port_str)
            rel_path = None
        else:
            parsed = urlsplit(target)
            dst_host = parsed.hostname or ""
            dst_port = parsed.port or (443 if parsed.scheme == "https" else 80)
            rel_path = parsed.path or "/"
            if parsed.query:
                rel_path += "?" + parsed.query

        if not dst_host:
            await self._send_error(client_writer, 400, "Bad Request")
            return

        up_reader, up_writer = await asyncio.wait_for(
            asyncio.open_connection(self.upstream.host, self.upstream.port),
            timeout=self.connect_timeout,
        )
        try:
            # RFC 1928 greeting
            methods = [0x00]
            if self.upstream.username is not None:
                methods.append(0x02)
            up_writer.write(bytes([0x05, len(methods), *methods]))
            await up_writer.drain()

            ver, chosen = await asyncio.wait_for(up_reader.readexactly(2), timeout=self.connect_timeout)
            if ver != 0x05 or chosen == 0xFF:
                raise ConnectionError("SOCKS5 method negotiation failed")

            if chosen == 0x02:
                # RFC 1929 username/password auth
                u = (self.upstream.username or "").encode("utf-8")
                p = (self.upstream.password or "").encode("utf-8")
                up_writer.write(bytes([0x01, len(u)]) + u + bytes([len(p)]) + p)
                await up_writer.drain()
                aver, astatus = await asyncio.wait_for(up_reader.readexactly(2), timeout=self.connect_timeout)
                if aver != 0x01 or astatus != 0x00:
                    raise PermissionError("SOCKS5 auth failed")

            # CONNECT request (prefer domain ATYP=0x03 to avoid local DNS leak)
            try:
                packed_ip = socket.inet_aton(dst_host)
                addr_bytes = bytes([0x01]) + packed_ip
            except OSError:
                host_b = dst_host.encode("idna")
                addr_bytes = bytes([0x03, len(host_b)]) + host_b

            up_writer.write(bytes([0x05, 0x01, 0x00]) + addr_bytes + struct.pack("!H", dst_port))
            await up_writer.drain()

            resp_head = await asyncio.wait_for(up_reader.readexactly(4), timeout=self.connect_timeout)
            if resp_head[0] != 0x05 or resp_head[1] != 0x00:
                raise ConnectionError(f"SOCKS5 CONNECT failed code={resp_head[1]}")
            atyp = resp_head[3]
            if atyp == 0x01:
                await up_reader.readexactly(4 + 2)
            elif atyp == 0x03:
                alen = (await up_reader.readexactly(1))[0]
                await up_reader.readexactly(alen + 2)
            elif atyp == 0x04:
                await up_reader.readexactly(16 + 2)

            if method == "CONNECT":
                client_writer.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                await client_writer.drain()
            else:
                cleaned = [
                    line for line in header_lines
                    if line and not line.lower().startswith("proxy-")
                ]
                if not any(line.lower().startswith("host:") for line in cleaned):
                    cleaned.insert(0, f"Host: {dst_host}:{dst_port}" if dst_port not in (80, 443) else f"Host: {dst_host}")
                req = f"{method} {rel_path} {version}\r\n" + "\r\n".join(cleaned) + "\r\n\r\n"
                up_writer.write(req.encode("latin-1"))
                await up_writer.drain()

            await self._pipe_bidirectional(client_reader, client_writer, up_reader, up_writer)
        finally:
            await self._close_writer(up_writer)

    async def _pipe_bidirectional(
        self,
        r1: asyncio.StreamReader,
        w1: asyncio.StreamWriter,
        r2: asyncio.StreamReader,
        w2: asyncio.StreamWriter,
    ) -> None:
        async def _copy(src: asyncio.StreamReader, dst: asyncio.StreamWriter) -> None:
            try:
                while True:
                    chunk = await src.read(65536)
                    if not chunk:
                        break
                    dst.write(chunk)
                    await dst.drain()
            except Exception:
                pass
            finally:
                try:
                    if dst.can_write_eof():
                        dst.write_eof()
                except Exception:
                    pass

        t1 = asyncio.create_task(_copy(r1, w2))
        t2 = asyncio.create_task(_copy(r2, w1))
        await asyncio.gather(t1, t2, return_exceptions=True)

    async def _send_error(self, writer: asyncio.StreamWriter, code: int, message: str) -> None:
        try:
            body = f"{code} {message}\n".encode("utf-8")
            resp = (
                f"HTTP/1.1 {code} {message}\r\n"
                f"Content-Type: text/plain; charset=utf-8\r\n"
                f"Content-Length: {len(body)}\r\n"
                f"Connection: close\r\n\r\n"
            ).encode("ascii") + body
            writer.write(resp)
            await writer.drain()
        except Exception:
            pass

    async def _close_writer(self, writer: asyncio.StreamWriter) -> None:
        try:
            if not writer.is_closing():
                writer.close()
            await writer.wait_closed()
        except Exception:
            pass
