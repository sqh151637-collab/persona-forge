from __future__ import annotations

import asyncio
import os
from pathlib import Path

import httpx

from persona_forge.config import AppConfig
from persona_forge.display.server_mode import server_mode_capabilities
from persona_forge.manager import ProfileManager
from persona_forge.models import ProfileCreateRequest


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def test_server_mode_xvfb_novnc_launch_and_clean_teardown(tmp_path: Path):
    caps = server_mode_capabilities()
    assert caps["ready"] is True, f"Expected Xvfb/x11vnc/websockify/noVNC on box: {caps}"

    async def _run():
        cfg = AppConfig(data_dir=tmp_path / "srv-mode-data", host="127.0.0.1", port=8895)
        mgr = ProfileManager(config=cfg)
        pids: list[int] = []
        try:
            prof = mgr.create_profile(
                ProfileCreateRequest(
                    name="server-mode-demo",
                    seed="srv-seed-01",
                    os="linux",
                    engine="camoucat",
                )
            )
            rec = await mgr.launch_profile(prof.id, mode="server")
            assert rec.runtime.status == "running"
            assert rec.runtime.mode == "server"
            assert rec.runtime.display is not None and rec.runtime.display.startswith(":")
            assert rec.runtime.novnc_port is not None
            assert rec.runtime.novnc_url is not None

            active = mgr.get_active_runtime(prof.id)
            assert active is not None and active.display_session is not None
            pids = list(active.display_session.pids)
            assert len(pids) == 3 and all(_pid_alive(pid) for pid in pids)

            # Verify noVNC web viewer responds HTTP 200 on loopback
            async with httpx.AsyncClient(timeout=5.0, trust_env=False) as client:
                r = await client.get(rec.runtime.novnc_url)
                assert r.status_code == 200
                assert "noVNC" in r.text or "vnc" in r.text.lower()

            # Stop profile and verify clean teardown with zero orphan processes
            stopped = await mgr.stop_profile(prof.id)
            assert stopped.runtime.status == "stopped"
            await asyncio.sleep(0.3)
            for pid in pids:
                assert not _pid_alive(pid), f"Orphan server-mode PID {pid} still alive!"
        finally:
            await mgr.shutdown()

    asyncio.run(_run())
