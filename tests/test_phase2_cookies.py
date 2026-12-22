from __future__ import annotations

import asyncio
from pathlib import Path

from persona_forge.config import AppConfig
from persona_forge.cookies.codec import (
    parse_cookies_json,
    parse_cookies_netscape,
    serialize_cookies_netscape,
)
from persona_forge.manager import ProfileManager
from persona_forge.models import ProfileCreateRequest


def test_cookie_codec_json_and_netscape_roundtrip():
    sample = [
        {
            "name": "pf_tok",
            "value": "CodecSecret_1122",
            "domain": ".example.org",
            "path": "/",
            "secure": True,
            "httpOnly": True,
            "expires": 1893456000,
        }
    ]
    parsed_json = parse_cookies_json(sample)
    assert len(parsed_json) == 1 and parsed_json[0]["name"] == "pf_tok"

    jar = serialize_cookies_netscape(parsed_json)
    assert "#HttpOnly_.example.org" in jar
    parsed_ns = parse_cookies_netscape(jar)
    assert len(parsed_ns) == 1
    assert parsed_ns[0]["value"] == "CodecSecret_1122"
    assert parsed_ns[0]["httpOnly"] is True
    assert parsed_ns[0]["secure"] is True


def test_profile_cookie_import_export_isolation_and_zero_log_leak(tmp_path: Path):
    async def _run():
        cfg = AppConfig(data_dir=tmp_path / "cookie-data", host="127.0.0.1", port=8894)
        mgr = ProfileManager(config=cfg)
        secret_val = "UltraSecretCookie_887766"
        try:
            p1 = mgr.create_profile(ProfileCreateRequest(name="cookie-p1", seed="ck-1", os="windows"))
            p2 = mgr.create_profile(ProfileCreateRequest(name="cookie-p2", seed="ck-2", os="macos"))

            # Import via Netscape format into Profile 1
            jar_text = f"# Netscape HTTP Cookie File\n.example.com\tTRUE\t/\tFALSE\t1893456000\tsession_id\t{secret_val}\n"
            imp = await mgr.import_cookies(p1.id, fmt="netscape", data=jar_text)
            assert imp["imported"] == 1

            # Export JSON from Profile 1 -> must contain imported cookie
            exp1 = await mgr.export_cookies(p1.id, fmt="json")
            assert any(c["name"] == "session_id" and c["value"] == secret_val for c in exp1["data"])

            # Export Netscape from Profile 1 -> must contain cookie
            exp1_ns = await mgr.export_cookies(p1.id, fmt="netscape")
            assert "session_id" in exp1_ns["data"]

            # Profile 2 must remain 100% isolated
            exp2 = await mgr.export_cookies(p2.id, fmt="json")
            assert not any(c["value"] == secret_val for c in exp2["data"])
        finally:
            await mgr.shutdown()

        # Verify cookie secret NEVER appears in logs
        log_text = cfg.log_file.read_text(encoding="utf-8")
        assert secret_val not in log_text

    asyncio.run(_run())
