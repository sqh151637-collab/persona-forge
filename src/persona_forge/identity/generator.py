from __future__ import annotations

import hashlib
import random
import secrets
from typing import Any

import yaml

from persona_forge.identity.catalog import (
    CHROMIUM_VERSION_STRINGS,
    FIREFOX_VERSION_STRINGS,
    FONT_CATALOG,
    GPU_CATALOG,
    HARDWARE_COMBOS,
    SCREEN_CATALOG,
    TIMEZONE_LOCALE_CATALOG,
)
from persona_forge.models import (
    BrandVersion,
    EngineName,
    HardwareSpec,
    IdentitySpec,
    OSName,
    ScreenSpec,
    UACHSpec,
    WebGLSpec,
    WindowSpec,
)


def _seeded_rng(seed: str) -> random.Random:
    digest = hashlib.sha256(seed.encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def _build_accept_language(languages: list[str]) -> str:
    if not languages:
        return "en-US,en;q=0.9"
    parts = [languages[0]]
    q = 0.9
    for lang in languages[1:]:
        parts.append(f"{lang};q={q:.1f}")
        q = max(0.1, round(q - 0.1, 1))
    return ",".join(parts)


def generate_identity(
    seed: str | None = None,
    os_name: OSName | None = None,
    engine: EngineName = "camoucat",
    timezone: str | None = None,
    locale: str | None = None,
) -> IdentitySpec:
    """Deterministically generate a self-consistent declarative IdentitySpec from a seed."""
    effective_seed = seed.strip() if seed and seed.strip() else f"pf-{secrets.token_hex(6)}"
    rng = _seeded_rng(effective_seed)

    target_os: OSName = os_name or rng.choice(["windows", "macos", "linux"])
    gpu = rng.choice(GPU_CATALOG[target_os])
    screen_preset = rng.choice(SCREEN_CATALOG[target_os])
    cores, memory_gb = rng.choice(HARDWARE_COMBOS)

    # Pick timezone & locale coherently
    tz_preset = rng.choice(TIMEZONE_LOCALE_CATALOG)
    if timezone:
        matched = [p for p in TIMEZONE_LOCALE_CATALOG if p.timezone == timezone]
        if matched:
            tz_preset = matched[0]
    effective_tz = timezone or tz_preset.timezone
    effective_locale = locale or tz_preset.locale
    base_lang = effective_locale.split("-")[0]
    languages = [effective_locale]
    if base_lang and base_lang not in languages:
        languages.append(base_lang)
    if base_lang != "en":
        languages.extend(["en-US", "en"])
    accept_language = _build_accept_language(languages)

    # Build OS + Engine coherent UA, Platform, OSCPU, UA-CH
    if engine == "camoucat":
        ff_ver = rng.choice(FIREFOX_VERSION_STRINGS)
        ff_major = ff_ver.split(".")[0]
        if target_os == "windows":
            ua = f"Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:{ff_ver}) Gecko/20100101 Firefox/{ff_ver}"
            platform = "Win32"
            oscpu = "Windows NT 10.0; Win64; x64"
            ch_platform, ch_ver, arch = "Windows", "15.0.0", "x86"
        elif target_os == "macos":
            ua = f"Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:{ff_ver}) Gecko/20100101 Firefox/{ff_ver}"
            platform = "MacIntel"
            oscpu = "Intel Mac OS X 10.15"
            ch_platform, ch_ver, arch = "macOS", "14.6.0", "arm" if "Apple" in gpu.vendor else "x86"
        else:
            ua = f"Mozilla/5.0 (X11; Linux x86_64; rv:{ff_ver}) Gecko/20100101 Firefox/{ff_ver}"
            platform = "Linux x86_64"
            oscpu = "Linux x86_64"
            ch_platform, ch_ver, arch = "Linux", "6.8.0", "x86"
        brands = [BrandVersion(brand="Firefox", version=ff_major)]
    else:
        cr_ver = rng.choice(CHROMIUM_VERSION_STRINGS)
        cr_major = cr_ver.split(".")[0]
        if target_os == "windows":
            ua = f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{cr_ver} Safari/537.36"
            platform = "Win32"
            oscpu = "Windows NT 10.0; Win64; x64"
            ch_platform, ch_ver, arch = "Windows", "15.0.0", "x86"
        elif target_os == "macos":
            ua = f"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{cr_ver} Safari/537.36"
            platform = "MacIntel"
            oscpu = "Intel Mac OS X 10_15_7"
            ch_platform, ch_ver, arch = "macOS", "14.6.0", "arm" if "Apple" in gpu.vendor else "x86"
        else:
            ua = f"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{cr_ver} Safari/537.36"
            platform = "Linux x86_64"
            oscpu = "Linux x86_64"
            ch_platform, ch_ver, arch = "Linux", "6.8.0", "x86"
        brands = [
            BrandVersion(brand="Not)A;Brand", version="99"),
            BrandVersion(brand="Chromium", version=cr_major),
            BrandVersion(brand="Google Chrome", version=cr_major),
        ]

    # Window fits cleanly inside screen available area
    margin_w = rng.choice([40, 80, 120])
    margin_h = rng.choice([40, 60, 80])
    outer_w = max(1024, min(screen_preset.avail_width, screen_preset.avail_width - margin_w))
    outer_h = max(680, min(screen_preset.avail_height, screen_preset.avail_height - margin_h))
    inner_w = max(960, outer_w - 16)
    inner_h = max(600, outer_h - 96)

    # Select OS-authentic font subset deterministically
    base_fonts = list(FONT_CATALOG[target_os])
    font_count = min(len(base_fonts), rng.randint(6, len(base_fonts)))
    fonts = base_fonts[:font_count]

    return IdentitySpec(
        schema_version="1.0",
        seed=effective_seed,
        engine=engine,
        os=target_os,
        user_agent=ua,
        platform=platform,
        oscpu=oscpu,
        ua_ch=UACHSpec(
            platform=ch_platform,
            platform_version=ch_ver,
            architecture=arch,
            bitness="64",
            mobile=False,
            brands=brands,
        ),
        screen=ScreenSpec(
            width=screen_preset.width,
            height=screen_preset.height,
            avail_width=screen_preset.avail_width,
            avail_height=screen_preset.avail_height,
            color_depth=30 if target_os == "macos" else 24,
            device_pixel_ratio=screen_preset.dpr,
        ),
        window=WindowSpec(
            outer_width=outer_w,
            outer_height=outer_h,
            inner_width=inner_w,
            inner_height=inner_h,
        ),
        hardware=HardwareSpec(
            concurrency=cores,
            device_memory=memory_gb,
            max_touch_points=0,
        ),
        webgl=WebGLSpec(
            vendor=gpu.vendor,
            renderer=gpu.renderer,
        ),
        fonts=fonts,
        timezone=effective_tz,
        locale=effective_locale,
        languages=languages,
        accept_language=accept_language,
        webrtc_policy="disable_non_proxied_udp",
    )


def identity_to_yaml(identity: IdentitySpec) -> str:
    data: dict[str, Any] = identity.model_dump(mode="json")
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)


def identity_from_yaml(text: str) -> IdentitySpec:
    data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise ValueError("identity.yaml must deserialize to a mapping")
    return IdentitySpec.model_validate(data)
