from __future__ import annotations

import asyncio
import logging
import os
import shutil
import socket
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger("persona_forge.display.server_mode")

NOVNC_WEB_DIRS = (
    Path("/usr/share/novnc"),
    Path("/usr/share/noVNC"),
)


def _find_novnc_dir() -> Path | None:
    for d in NOVNC_WEB_DIRS:
        if d.exists() and (d / "vnc.html").exists():
            return d
    return None


def server_mode_capabilities() -> dict[str, object]:
    xvfb = shutil.which("Xvfb")
    x11vnc = shutil.which("x11vnc")
    websockify = shutil.which("websockify")
    novnc_dir = _find_novnc_dir()
    ready = bool(xvfb and x11vnc and websockify and novnc_dir)
    return {
        "ready": ready,
        "xvfb": xvfb,
        "x11vnc": x11vnc,
        "websockify": websockify,
        "novnc_dir": str(novnc_dir) if novnc_dir else None,
    }


def _alloc_free_port(host: str = "127.0.0.1") -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        return int(s.getsockname()[1])


def _alloc_free_display(start: int = 110, end: int = 299) -> int:
    for num in range(start, end):
        lock = Path(f"/tmp/.X{num}-lock")
        sock = Path(f"/tmp/.X11-unix/X{num}")
        if not lock.exists() and not sock.exists():
            return num
    raise RuntimeError("No free Xvfb display numbers available in range :110..:299")


async def _wait_for_port(host: str, port: int, timeout: float = 8.0) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < deadline:
        try:
            reader, writer = await asyncio.open_connection(host, port)
            writer.close()
            await writer.wait_closed()
            return
        except OSError:
            await asyncio.sleep(0.12)
    raise TimeoutError(f"Timed out waiting for {host}:{port} to listen")


def _terminate_proc(proc: subprocess.Popen[bytes] | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=3.0)
    except Exception:
        try:
            proc.kill()
            proc.wait(timeout=2.0)
        except Exception:
            pass


@dataclass
class ServerDisplaySession:
    profile_id: str
    display_num: int
    display: str
    vnc_port: int
    novnc_host: str
    novnc_port: int
    novnc_url: str
    xvfb_proc: subprocess.Popen[bytes]
    vnc_proc: subprocess.Popen[bytes]
    websockify_proc: subprocess.Popen[bytes]
    pids: list[int] = field(default_factory=list)

    def stop(self) -> None:
        # Stop in reverse startup order: websockify -> x11vnc -> Xvfb
        _terminate_proc(self.websockify_proc)
        _terminate_proc(self.vnc_proc)
        _terminate_proc(self.xvfb_proc)
        logger.info(
            "Stopped server display session for profile=%s display=%s novnc_port=%d",
            self.profile_id,
            self.display,
            self.novnc_port,
        )


class ServerDisplayManager:
    """Manages per-profile Xvfb + x11vnc + websockify/noVNC sessions with strict loopback defaults and clean teardown."""

    def __init__(self, bind_host: str = "127.0.0.1") -> None:
        self.bind_host = bind_host

    async def start(
        self,
        profile_id: str,
        width: int = 1280,
        height: int = 800,
    ) -> ServerDisplaySession:
        caps = server_mode_capabilities()
        if not caps["ready"]:
            raise RuntimeError(f"Server mode prerequisites missing: {caps}")

        display_num = _alloc_free_display()
        display = f":{display_num}"
        vnc_port = _alloc_free_port("127.0.0.1")
        novnc_port = _alloc_free_port(self.bind_host)
        novnc_dir = str(caps["novnc_dir"])

        xvfb_proc: subprocess.Popen[bytes] | None = None
        vnc_proc: subprocess.Popen[bytes] | None = None
        ws_proc: subprocess.Popen[bytes] | None = None

        try:
            xvfb_proc = subprocess.Popen(
                [
                    str(caps["xvfb"]),
                    display,
                    "-screen",
                    "0",
                    f"{width}x{height}x24",
                    "-ac",
                    "-nolisten",
                    "tcp",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            # Wait briefly for X11 socket to appear
            x_sock = Path(f"/tmp/.X11-unix/X{display_num}")
            for _ in range(50):
                if x_sock.exists():
                    break
                if xvfb_proc.poll() is not None:
                    raise RuntimeError(f"Xvfb exited early with code {xvfb_proc.returncode}")
                await asyncio.sleep(0.1)

            vnc_proc = subprocess.Popen(
                [
                    str(caps["x11vnc"]),
                    "-display",
                    display,
                    "-rfbport",
                    str(vnc_port),
                    "-listen",
                    "127.0.0.1",
                    "-nopw",
                    "-forever",
                    "-shared",
                    "-noxdamage",
                    "-quiet",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            await _wait_for_port("127.0.0.1", vnc_port, timeout=6.0)

            ws_proc = subprocess.Popen(
                [
                    str(caps["websockify"]),
                    "--web",
                    novnc_dir,
                    f"{self.bind_host}:{novnc_port}",
                    f"127.0.0.1:{vnc_port}",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            probe_host = "127.0.0.1" if self.bind_host in ("0.0.0.0", "::") else self.bind_host
            await _wait_for_port(probe_host, novnc_port, timeout=6.0)

            novnc_url = f"http://{probe_host}:{novnc_port}/vnc.html?autoconnect=true&resize=scale"
            session = ServerDisplaySession(
                profile_id=profile_id,
                display_num=display_num,
                display=display,
                vnc_port=vnc_port,
                novnc_host=self.bind_host,
                novnc_port=novnc_port,
                novnc_url=novnc_url,
                xvfb_proc=xvfb_proc,
                vnc_proc=vnc_proc,
                websockify_proc=ws_proc,
                pids=[xvfb_proc.pid, vnc_proc.pid, ws_proc.pid],
            )
            logger.info(
                "Started server display session for profile=%s display=%s novnc=%s",
                profile_id,
                display,
                novnc_url,
            )
            return session
        except Exception:
            _terminate_proc(ws_proc)
            _terminate_proc(vnc_proc)
            _terminate_proc(xvfb_proc)
            raise
