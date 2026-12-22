from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from persona_forge.api.app import create_app
from persona_forge.config import AppConfig


def test_concurrency_limit_env_and_http_429(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("PERSONA_FORGE_MAX_CONCURRENT", "2")
    env_cfg = AppConfig.from_env(data_dir=tmp_path / "env-test")
    assert env_cfg.max_concurrent_profiles == 2

    cfg = AppConfig(data_dir=tmp_path / "conc-test", host="127.0.0.1", port=8898, max_concurrent_profiles=1)
    app = create_app(cfg)
    with TestClient(app) as client:
        h = client.get("/api/health").json()
        assert h["max_concurrent_profiles"] == 1
        assert h["running_count"] == 0

        p1 = client.post("/api/profiles", json={"name": "conc-1", "seed": "c1", "os": "windows", "engine": "camoucat"}).json()["profile"]["id"]
        p2 = client.post("/api/profiles", json={"name": "conc-2", "seed": "c2", "os": "linux", "engine": "camoucat"}).json()["profile"]["id"]

        r1 = client.post(f"/api/profiles/{p1}/launch", json={"headless": True})
        assert r1.status_code == 200
        assert client.get("/api/health").json()["running_count"] == 1

        # Second launch MUST be rejected with HTTP 429 Too Many Requests
        r2 = client.post(f"/api/profiles/{p2}/launch", json={"headless": True})
        assert r2.status_code == 429
        assert "Concurrency limit reached" in r2.json()["detail"]

        # After stopping p1, p2 launches cleanly
        assert client.post(f"/api/profiles/{p1}/stop").status_code == 200
        assert client.get("/api/health").json()["running_count"] == 0
        r2_ok = client.post(f"/api/profiles/{p2}/launch", json={"headless": True})
        assert r2_ok.status_code == 200
        assert client.post(f"/api/profiles/{p2}/stop").status_code == 200
