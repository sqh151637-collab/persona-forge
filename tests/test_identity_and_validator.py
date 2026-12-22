from __future__ import annotations

from persona_forge.identity.generator import generate_identity, identity_from_yaml, identity_to_yaml
from persona_forge.identity.validator import validate_profile_consistency
from persona_forge.models import ProxyConfigInput


def test_deterministic_seed_generation():
    id1 = generate_identity(seed="persona-seed-42", os_name="windows", timezone="America/New_York", locale="en-US")
    id2 = generate_identity(seed="persona-seed-42", os_name="windows", timezone="America/New_York", locale="en-US")
    assert id1 == id2
    yaml_text = identity_to_yaml(id1)
    assert identity_from_yaml(yaml_text) == id1


def test_all_os_generated_identities_pass_all_12_rules():
    for os_name in ("windows", "macos", "linux"):
        ident = generate_identity(seed=f"clean-{os_name}-01", os_name=os_name)
        report = validate_profile_consistency(ident, engine="camoucat")
        assert len(report.rules) == 12
        assert report.can_launch is True
        assert report.block_count == 0
        assert report.overall_status == "pass"


def test_contradictory_identity_is_blocked_with_explicit_reasons():
    ident = generate_identity(seed="bad-mix", os_name="macos")
    # Inject deliberate contradictions: Windows platform, Windows font, Direct3D GPU, bad WebRTC + proxy
    bad = ident.model_copy(
        update={
            "platform": "Win32",
            "oscpu": "Windows NT 10.0; Win64; x64",
            "fonts": ["Segoe UI", "Calibri"],
            "webgl": ident.webgl.model_copy(
                update={
                    "vendor": "Google Inc. (NVIDIA)",
                    "renderer": "ANGLE (NVIDIA, NVIDIA GeForce GTX 980 Direct3D11 vs_5_0 ps_5_0), or similar",
                }
            ),
            "webrtc_policy": "allow_all",
        }
    )
    proxy = ProxyConfigInput(enabled=True, scheme="http", host="127.0.0.1", port=9000, username="u", password="p")
    report = validate_profile_consistency(bad, engine="camoucat", proxy=proxy)
    assert report.can_launch is False
    assert report.overall_status == "block"
    blocked_ids = {r.id for r in report.rules if r.status == "block"}
    assert "R02_UA_PLATFORM_MATCH" in blocked_ids
    assert "R03_OS_FONTS_MATCH" in blocked_ids
    assert "R04_OS_GPU_WEBGL_MATCH" in blocked_ids
    assert "R10_WEBRTC_POLICY" in blocked_ids
    for r in report.rules:
        assert r.reason.strip()
