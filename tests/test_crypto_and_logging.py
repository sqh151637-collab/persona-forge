from __future__ import annotations

import logging
import stat
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from persona_forge.api.app import create_app
from persona_forge.config import AppConfig
from persona_forge.crypto import SecretBox
from persona_forge.logging_setup import configure_logging, secret_registry


def test_secret_box_key_permissions_and_encryption(tmp_path: Path):
    key_path = tmp_path / "master.key"
    box = SecretBox(key_path)
    mode = stat.S_IMODE(key_path.stat().st_mode)
    assert mode == 0o600

    secret = "SuperSecretProxyPass!2026"
    ct = box.encrypt(secret)
    assert ct is not None and secret not in ct
    assert box.decrypt(ct) == secret


def test_non_loopback_requires_token_and_enforces_auth(tmp_path: Path):
    cfg_bad = AppConfig(data_dir=tmp_path / "d1", host="0.0.0.0", port=8787, api_token=None)
    with pytest.raises(ValueError, match="Refusing to bind to non-loopback"):
        cfg_bad.validate_network_security()

    token = "pf-token-9988776655"
    cfg_ok = AppConfig(data_dir=tmp_path / "d2", host="0.0.0.0", port=8787, api_token=token)
    app = create_app(cfg_ok)
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/profiles").status_code == 401
        assert client.get("/api/profiles", headers={"Authorization": "Bearer wrong"}).status_code == 401
        assert client.get("/api/profiles", headers={"Authorization": f"Bearer {token}"}).status_code == 200

    log_text = cfg_ok.log_file.read_text(encoding="utf-8")
    assert token not in log_text


def test_log_redaction_scrubs_secrets(tmp_path: Path):
    log_file = tmp_path / "audit.log"
    logger = configure_logging(log_file)
    pw = "MyUltraSecretProxyPass_9182"
    tok = "BearerTopSecretToken_7744"
    cookie = "sessionid=CookieSecretValue_5511"
    secret_registry.register(pw)
    secret_registry.register(tok)
    secret_registry.register("CookieSecretValue_5511")

    logger.info("Testing leak prevention: http://alice:%s@127.0.0.1:8080 Authorization: Bearer %s Cookie: %s", pw, tok, cookie)
    content = log_file.read_text(encoding="utf-8")
    assert pw not in content
    assert tok not in content
    assert "CookieSecretValue_5511" not in content
    assert "[REDACTED]" in content
