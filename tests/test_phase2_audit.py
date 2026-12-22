from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi.testclient import TestClient

from persona_forge.api.app import create_app
from persona_forge.config import AppConfig
from persona_forge.manager import ProfileManager
from persona_forge.models import ProfileCreateRequest


def test_builtin_local_audit_worker_iframe_and_cross_restart_stability(tmp_path: Path):
    async def _run():
        cfg = AppConfig(data_dir=tmp_path / "audit-data", host="127.0.0.1", port=8892)
        mgr = ProfileManager(config=cfg)
        try:
            prof = mgr.create_profile(
                ProfileCreateRequest(
                    name="audit-camoucat-01",
                    seed="audit-seed-99",
                    os="windows",
                    engine="camoucat",
                    timezone="America/New_York",
                    locale="en-US",
                )
            )
            report = await mgr.run_audit(prof.id, compare_restart=True)
            assert report["profile_id"] == prof.id
            assert report["navigator"]["userAgent"] == prof.identity.user_agent
            assert report["navigator"]["platform"] == prof.identity.platform
            assert report["intl"]["timeZone"] == "America/New_York"
            assert report["canvas"]["supported"] is True and report["canvas"]["hash"]
            assert report["audio"]["supported"] is True and report["audio"]["hash"]
            assert report["webrtc"]["non_proxied_udp_blocked"] is True
            assert report["consistency"]["worker_ok"] is True
            assert report["consistency"]["iframe_ok"] is True
            assert report["consistency"]["worker_matches"] is True
            assert report["consistency"]["iframe_matches"] is True
            assert report["stability_diff"]["has_baseline"] is True
            assert report["stability_diff"]["stable"] is True
            assert report["cross_restart_verified"] is True

            audits = mgr.list_audits(prof.id)
            assert len(audits) == 1
            latest = mgr.get_latest_audit(prof.id)
            assert latest is not None and latest["canvas"]["hash"] == report["canvas"]["hash"]
        finally:
            await mgr.shutdown()

    asyncio.run(_run())


def test_audit_page_served_by_fastapi(tmp_path: Path):
    cfg = AppConfig(data_dir=tmp_path / "audit-api", host="127.0.0.1", port=8893)
    app = create_app(cfg)
    with TestClient(app) as client:
        r1 = client.get("/audit")
        assert r1.status_code == 200 and "__PERSONA_FORGE_AUDIT_DONE__" in r1.text
        r2 = client.get("/audit/frame")
        assert r2.status_code == 200 and "pf-audit-iframe" in r2.text
        r3 = client.get("/audit/worker.js")
        assert r3.status_code == 200 and "self.onmessage" in r3.text
