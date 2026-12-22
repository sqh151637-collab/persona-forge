from __future__ import annotations

import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from persona_forge.identity.catalog import (
    LINUX_ONLY_FONTS,
    MACOS_ONLY_FONTS,
    TIMEZONE_TO_PRIMARY_LANG,
    WINDOWS_ONLY_FONTS,
)
from persona_forge.models import (
    GeoIPResult,
    IdentitySpec,
    ProxyConfigInput,
    ProxyConfigPublic,
    RuleResult,
    RuleStatus,
    ValidationReport,
)

_VALID_MEMORY_GB = {2, 4, 8, 16, 32, 64}
_VALID_CORES = {2, 4, 6, 8, 10, 12, 16, 20, 24, 32}


def _detect_ua_os(ua: str) -> str | None:
    u = ua.lower()
    if "windows nt" in u:
        return "windows"
    if "macintosh" in u or "mac os x" in u:
        return "macos"
    if "linux" in u or "x11;" in u:
        return "linux"
    return None


def _r01_ua_uach(identity: IdentitySpec) -> RuleResult:
    ua_os = _detect_ua_os(identity.user_agent)
    ch_plat = identity.ua_ch.platform.lower()
    expected_ch = {"windows": "windows", "macos": "macos", "linux": "linux"}

    if ua_os is None:
        return RuleResult(
            id="R01_UA_UACH_CONSISTENCY",
            name="User-Agent vs UA-CH Coherence",
            status="block",
            reason="Cannot determine operating system from User-Agent string.",
            details={"user_agent": identity.user_agent, "ua_ch_platform": identity.ua_ch.platform},
        )
    if ua_os != identity.os or ch_plat != expected_ch[identity.os]:
        return RuleResult(
            id="R01_UA_UACH_CONSISTENCY",
            name="User-Agent vs UA-CH Coherence",
            status="block",
            reason=(
                f"Contradictory OS signals: declared os='{identity.os}', "
                f"User-Agent implies '{ua_os}', UA-CH platform is '{identity.ua_ch.platform}'."
            ),
            details={"os": identity.os, "ua_os": ua_os, "ua_ch_platform": identity.ua_ch.platform},
        )
    if identity.ua_ch.mobile and "mobile" not in identity.user_agent.lower():
        return RuleResult(
            id="R01_UA_UACH_CONSISTENCY",
            name="User-Agent vs UA-CH Coherence",
            status="block",
            reason="UA-CH declares mobile=true while User-Agent is a desktop browser.",
            details={"mobile": identity.ua_ch.mobile},
        )
    return RuleResult(
        id="R01_UA_UACH_CONSISTENCY",
        name="User-Agent vs UA-CH Coherence",
        status="pass",
        reason=f"User-Agent, declared OS ('{identity.os}'), and UA-CH platform ('{identity.ua_ch.platform}') align.",
        details={"os": identity.os, "ua_ch_platform": identity.ua_ch.platform},
    )


def _r02_ua_platform(identity: IdentitySpec) -> RuleResult:
    valid_platforms = {
        "windows": {"Win32", "Win64"},
        "macos": {"MacIntel"},
        "linux": {"Linux x86_64", "Linux aarch64"},
    }
    if identity.platform not in valid_platforms[identity.os]:
        return RuleResult(
            id="R02_UA_PLATFORM_MATCH",
            name="OS vs navigator.platform Match",
            status="block",
            reason=(
                f"navigator.platform '{identity.platform}' is impossible on OS '{identity.os}'. "
                f"Expected one of {sorted(valid_platforms[identity.os])}."
            ),
            details={"os": identity.os, "platform": identity.platform},
        )
    oscpu_l = identity.oscpu.lower()
    if identity.os == "windows" and "windows" not in oscpu_l:
        return RuleResult(
            id="R02_UA_PLATFORM_MATCH",
            name="OS vs navigator.platform Match",
            status="block",
            reason=f"navigator.oscpu '{identity.oscpu}' does not match Windows OS.",
            details={"os": identity.os, "oscpu": identity.oscpu},
        )
    if identity.os == "macos" and "mac" not in oscpu_l:
        return RuleResult(
            id="R02_UA_PLATFORM_MATCH",
            name="OS vs navigator.platform Match",
            status="block",
            reason=f"navigator.oscpu '{identity.oscpu}' does not match macOS.",
            details={"os": identity.os, "oscpu": identity.oscpu},
        )
    if identity.os == "linux" and "linux" not in oscpu_l:
        return RuleResult(
            id="R02_UA_PLATFORM_MATCH",
            name="OS vs navigator.platform Match",
            status="block",
            reason=f"navigator.oscpu '{identity.oscpu}' does not match Linux OS.",
            details={"os": identity.os, "oscpu": identity.oscpu},
        )
    return RuleResult(
        id="R02_UA_PLATFORM_MATCH",
        name="OS vs navigator.platform Match",
        status="pass",
        reason=f"navigator.platform ('{identity.platform}') and oscpu ('{identity.oscpu}') match {identity.os}.",
        details={"platform": identity.platform, "oscpu": identity.oscpu},
    )


def _r03_os_fonts(identity: IdentitySpec) -> RuleResult:
    lowered = {f.strip().lower() for f in identity.fonts if f.strip()}
    if not lowered:
        return RuleResult(
            id="R03_OS_FONTS_MATCH",
            name="OS vs System Fonts Coherence",
            status="warn",
            reason="No fonts declared; browser will rely entirely on engine defaults.",
            details={"font_count": 0},
        )
    conflicts: list[str] = []
    if identity.os == "windows":
        conflicts = sorted(lowered & (MACOS_ONLY_FONTS | LINUX_ONLY_FONTS))
    elif identity.os == "macos":
        conflicts = sorted(lowered & (WINDOWS_ONLY_FONTS | LINUX_ONLY_FONTS))
    elif identity.os == "linux":
        conflicts = sorted(lowered & (WINDOWS_ONLY_FONTS | MACOS_ONLY_FONTS))

    if conflicts:
        return RuleResult(
            id="R03_OS_FONTS_MATCH",
            name="OS vs System Fonts Coherence",
            status="block",
            reason=f"Fonts {conflicts} belong to another operating system and contradict os='{identity.os}'.",
            details={"os": identity.os, "conflicting_fonts": conflicts},
        )
    return RuleResult(
        id="R03_OS_FONTS_MATCH",
        name="OS vs System Fonts Coherence",
        status="pass",
        reason=f"All {len(lowered)} declared fonts are authentic for {identity.os}.",
        details={"font_count": len(lowered)},
    )


def _r04_os_gpu_webgl(identity: IdentitySpec) -> RuleResult:
    vendor_l = identity.webgl.vendor.lower()
    renderer_l = identity.webgl.renderer.lower()

    if identity.os == "macos":
        if "direct3d" in renderer_l or "d3d11" in renderer_l or "mesa" in vendor_l or "llvmpipe" in renderer_l:
            return RuleResult(
                id="R04_OS_GPU_WEBGL_MATCH",
                name="OS vs WebGL GPU Coherence",
                status="block",
                reason=f"macOS cannot expose Windows/Linux WebGL renderer '{identity.webgl.renderer}'.",
                details={"os": identity.os, "vendor": identity.webgl.vendor, "renderer": identity.webgl.renderer},
            )
    elif identity.os == "windows":
        if "apple" in vendor_l or "apple m" in renderer_l or "mesa" in vendor_l or "llvmpipe" in renderer_l:
            return RuleResult(
                id="R04_OS_GPU_WEBGL_MATCH",
                name="OS vs WebGL GPU Coherence",
                status="block",
                reason=f"Windows cannot expose macOS/Linux WebGL GPU '{identity.webgl.vendor} / {identity.webgl.renderer}'.",
                details={"os": identity.os, "vendor": identity.webgl.vendor, "renderer": identity.webgl.renderer},
            )
    elif identity.os == "linux":
        if "apple" in vendor_l or "apple m" in renderer_l or "direct3d" in renderer_l or "d3d11" in renderer_l:
            return RuleResult(
                id="R04_OS_GPU_WEBGL_MATCH",
                name="OS vs WebGL GPU Coherence",
                status="block",
                reason=f"Linux cannot expose Windows Direct3D or Apple Silicon WebGL GPU '{identity.webgl.renderer}'.",
                details={"os": identity.os, "vendor": identity.webgl.vendor, "renderer": identity.webgl.renderer},
            )
    return RuleResult(
        id="R04_OS_GPU_WEBGL_MATCH",
        name="OS vs WebGL GPU Coherence",
        status="pass",
        reason=f"WebGL GPU ('{identity.webgl.vendor}') is coherent with {identity.os}.",
        details={"vendor": identity.webgl.vendor, "renderer": identity.webgl.renderer},
    )


def _r05_screen_geometry(identity: IdentitySpec) -> RuleResult:
    s = identity.screen
    if s.width < 800 or s.height < 600:
        return RuleResult(
            id="R05_SCREEN_GEOMETRY_PLAUSIBILITY",
            name="Screen Geometry & DPR Plausibility",
            status="block",
            reason=f"Desktop screen {s.width}x{s.height} is below realistic desktop minimum (800x600).",
            details={"width": s.width, "height": s.height},
        )
    if s.avail_width > s.width or s.avail_height > s.height:
        return RuleResult(
            id="R05_SCREEN_GEOMETRY_PLAUSIBILITY",
            name="Screen Geometry & DPR Plausibility",
            status="block",
            reason=f"Available screen ({s.avail_width}x{s.avail_height}) exceeds physical screen ({s.width}x{s.height}).",
            details={"avail": [s.avail_width, s.avail_height], "screen": [s.width, s.height]},
        )
    ratio = s.width / s.height
    if ratio < 1.2 or ratio > 2.5:
        return RuleResult(
            id="R05_SCREEN_GEOMETRY_PLAUSIBILITY",
            name="Screen Geometry & DPR Plausibility",
            status="warn",
            reason=f"Unusual desktop aspect ratio ({ratio:.2f}) for {s.width}x{s.height}.",
            details={"aspect_ratio": round(ratio, 2)},
        )
    if s.device_pixel_ratio not in (1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0):
        return RuleResult(
            id="R05_SCREEN_GEOMETRY_PLAUSIBILITY",
            name="Screen Geometry & DPR Plausibility",
            status="warn",
            reason=f"Non-standard devicePixelRatio ({s.device_pixel_ratio}).",
            details={"dpr": s.device_pixel_ratio},
        )
    return RuleResult(
        id="R05_SCREEN_GEOMETRY_PLAUSIBILITY",
        name="Screen Geometry & DPR Plausibility",
        status="pass",
        reason=f"Screen {s.width}x{s.height} (avail {s.avail_width}x{s.avail_height}, DPR {s.device_pixel_ratio}) is plausible.",
        details={"width": s.width, "height": s.height, "dpr": s.device_pixel_ratio},
    )


def _r06_window_bounds(identity: IdentitySpec) -> RuleResult:
    s = identity.screen
    w = identity.window
    if w.outer_width > s.avail_width or w.outer_height > s.avail_height:
        return RuleResult(
            id="R06_WINDOW_VS_SCREEN_BOUNDS",
            name="Window vs Screen Bounds",
            status="block",
            reason=(
                f"Window outer size ({w.outer_width}x{w.outer_height}) exceeds "
                f"screen available area ({s.avail_width}x{s.avail_height})."
            ),
            details={"outer": [w.outer_width, w.outer_height], "avail": [s.avail_width, s.avail_height]},
        )
    if w.inner_width > w.outer_width or w.inner_height > w.outer_height:
        return RuleResult(
            id="R06_WINDOW_VS_SCREEN_BOUNDS",
            name="Window vs Screen Bounds",
            status="block",
            reason=(
                f"Window inner viewport ({w.inner_width}x{w.inner_height}) exceeds "
                f"outer window ({w.outer_width}x{w.outer_height})."
            ),
            details={"inner": [w.inner_width, w.inner_height], "outer": [w.outer_width, w.outer_height]},
        )
    return RuleResult(
        id="R06_WINDOW_VS_SCREEN_BOUNDS",
        name="Window vs Screen Bounds",
        status="pass",
        reason=f"Viewport {w.inner_width}x{w.inner_height} fits cleanly inside outer window {w.outer_width}x{w.outer_height} and screen.",
        details={"inner": [w.inner_width, w.inner_height], "outer": [w.outer_width, w.outer_height]},
    )


def _r07_hardware(identity: IdentitySpec) -> RuleResult:
    hw = identity.hardware
    if hw.concurrency not in _VALID_CORES or hw.device_memory not in _VALID_MEMORY_GB:
        return RuleResult(
            id="R07_HARDWARE_PLAUSIBILITY",
            name="CPU Cores & Memory Plausibility",
            status="block",
            reason=(
                f"Unrealistic hardware profile: {hw.concurrency} CPU cores / {hw.device_memory} GB RAM. "
                f"Expected realistic core count {sorted(_VALID_CORES)} and memory {sorted(_VALID_MEMORY_GB)}."
            ),
            details={"concurrency": hw.concurrency, "device_memory": hw.device_memory},
        )
    if hw.concurrency >= 16 and hw.device_memory <= 4:
        return RuleResult(
            id="R07_HARDWARE_PLAUSIBILITY",
            name="CPU Cores & Memory Plausibility",
            status="warn",
            reason=f"High core count ({hw.concurrency}) paired with very low RAM ({hw.device_memory} GB) looks anomalous.",
            details={"concurrency": hw.concurrency, "device_memory": hw.device_memory},
        )
    return RuleResult(
        id="R07_HARDWARE_PLAUSIBILITY",
        name="CPU Cores & Memory Plausibility",
        status="pass",
        reason=f"Hardware ({hw.concurrency} cores, {hw.device_memory} GB RAM) matches common desktop configurations.",
        details={"concurrency": hw.concurrency, "device_memory": hw.device_memory},
    )


def _r08_timezone_geoip(identity: IdentitySpec, geoip: GeoIPResult | None) -> RuleResult:
    try:
        ZoneInfo(identity.timezone)
    except ZoneInfoNotFoundError:
        return RuleResult(
            id="R08_TIMEZONE_FORMAT_AND_GEOIP",
            name="Timezone Validity & Proxy GeoIP Alignment",
            status="block",
            reason=f"Invalid IANA timezone '{identity.timezone}'.",
            details={"timezone": identity.timezone},
        )
    if geoip and geoip.ok and geoip.suggested_timezone:
        if geoip.suggested_timezone != identity.timezone:
            return RuleResult(
                id="R08_TIMEZONE_FORMAT_AND_GEOIP",
                name="Timezone Validity & Proxy GeoIP Alignment",
                status="warn",
                reason=(
                    f"Identity timezone '{identity.timezone}' differs from proxy exit GeoIP "
                    f"suggestion '{geoip.suggested_timezone}' ({geoip.exit_ip})."
                ),
                details={
                    "identity_timezone": identity.timezone,
                    "geoip_timezone": geoip.suggested_timezone,
                    "exit_ip": geoip.exit_ip,
                },
            )
        return RuleResult(
            id="R08_TIMEZONE_FORMAT_AND_GEOIP",
            name="Timezone Validity & Proxy GeoIP Alignment",
            status="pass",
            reason=f"Timezone '{identity.timezone}' matches proxy exit GeoIP ({geoip.exit_ip}).",
            details={"timezone": identity.timezone, "exit_ip": geoip.exit_ip},
        )
    return RuleResult(
        id="R08_TIMEZONE_FORMAT_AND_GEOIP",
        name="Timezone Validity & Proxy GeoIP Alignment",
        status="pass",
        reason=f"Timezone '{identity.timezone}' is a valid IANA zone (no proxy GeoIP mismatch detected).",
        details={"timezone": identity.timezone},
    )


def _r09_locale_language(identity: IdentitySpec, geoip: GeoIPResult | None) -> RuleResult:
    if not re.match(r"^[a-z]{2,3}(-[A-Z]{2})?$", identity.locale):
        return RuleResult(
            id="R09_LOCALE_ACCEPT_LANGUAGE_GEOIP",
            name="Locale & Accept-Language Coherence",
            status="block",
            reason=f"Malformed BCP-47 locale '{identity.locale}'.",
            details={"locale": identity.locale},
        )
    if not identity.languages or identity.languages[0] != identity.locale:
        return RuleResult(
            id="R09_LOCALE_ACCEPT_LANGUAGE_GEOIP",
            name="Locale & Accept-Language Coherence",
            status="block",
            reason=f"Primary navigator.languages[0] must match locale '{identity.locale}'.",
            details={"locale": identity.locale, "languages": identity.languages},
        )
    if not identity.accept_language.startswith(identity.locale):
        return RuleResult(
            id="R09_LOCALE_ACCEPT_LANGUAGE_GEOIP",
            name="Locale & Accept-Language Coherence",
            status="block",
            reason=f"Accept-Language header '{identity.accept_language}' does not start with locale '{identity.locale}'.",
            details={"locale": identity.locale, "accept_language": identity.accept_language},
        )
    primary_lang = identity.locale.split("-")[0].lower()
    for prefix, allowed_langs in TIMEZONE_TO_PRIMARY_LANG.items():
        if identity.timezone.startswith(prefix) and primary_lang not in allowed_langs:
            return RuleResult(
                id="R09_LOCALE_ACCEPT_LANGUAGE_GEOIP",
                name="Locale & Accept-Language Coherence",
                status="warn",
                reason=(
                    f"Locale '{identity.locale}' is uncommon for timezone '{identity.timezone}' "
                    f"(typical primary languages: {sorted(allowed_langs)})."
                ),
                details={"locale": identity.locale, "timezone": identity.timezone},
            )
    if geoip and geoip.ok and geoip.suggested_locale:
        if geoip.suggested_locale.split("-")[0].lower() != primary_lang:
            return RuleResult(
                id="R09_LOCALE_ACCEPT_LANGUAGE_GEOIP",
                name="Locale & Accept-Language Coherence",
                status="warn",
                reason=f"Locale '{identity.locale}' differs from proxy GeoIP suggestion '{geoip.suggested_locale}'.",
                details={"locale": identity.locale, "suggested_locale": geoip.suggested_locale},
            )
    return RuleResult(
        id="R09_LOCALE_ACCEPT_LANGUAGE_GEOIP",
        name="Locale & Accept-Language Coherence",
        status="pass",
        reason=f"Locale '{identity.locale}', navigator.languages, and Accept-Language are consistent.",
        details={"locale": identity.locale, "accept_language": identity.accept_language},
    )


def _r10_webrtc_policy(identity: IdentitySpec, proxy_enabled: bool) -> RuleResult:
    if identity.webrtc_policy == "allow_all":
        status: RuleStatus = "block" if proxy_enabled else "warn"
        return RuleResult(
            id="R10_WEBRTC_POLICY",
            name="WebRTC Non-Proxied UDP Leak Policy",
            status=status,
            reason=(
                "webrtc_policy='allow_all' risks leaking the host IP via non-proxied UDP when using a proxy. "
                "Set to 'disable_non_proxied_udp' or 'disabled'."
            ),
            details={"webrtc_policy": identity.webrtc_policy, "proxy_enabled": proxy_enabled},
        )
    return RuleResult(
        id="R10_WEBRTC_POLICY",
        name="WebRTC Non-Proxied UDP Leak Policy",
        status="pass",
        reason=f"WebRTC leak protection active (policy='{identity.webrtc_policy}').",
        details={"webrtc_policy": identity.webrtc_policy},
    )


def _r11_proxy_integrity(proxy: ProxyConfigPublic | ProxyConfigInput | None) -> RuleResult:
    if proxy is None or not proxy.enabled:
        return RuleResult(
            id="R11_PROXY_CONFIG_INTEGRITY",
            name="Proxy Configuration & Credential Integrity",
            status="pass",
            reason="Direct mode (no upstream proxy enabled).",
            details={"enabled": False},
        )
    if not proxy.host or not proxy.host.strip():
        return RuleResult(
            id="R11_PROXY_CONFIG_INTEGRITY",
            name="Proxy Configuration & Credential Integrity",
            status="block",
            reason="Proxy is enabled but upstream host is empty.",
            details={"scheme": proxy.scheme, "port": proxy.port},
        )
    if not (1 <= int(proxy.port) <= 65535):
        return RuleResult(
            id="R11_PROXY_CONFIG_INTEGRITY",
            name="Proxy Configuration & Credential Integrity",
            status="block",
            reason=f"Proxy port {proxy.port} is out of valid range (1-65535).",
            details={"host": proxy.host, "port": proxy.port},
        )
    has_pw = proxy.has_password if isinstance(proxy, ProxyConfigPublic) else bool(proxy.password)
    if proxy.username and not has_pw:
        return RuleResult(
            id="R11_PROXY_CONFIG_INTEGRITY",
            name="Proxy Configuration & Credential Integrity",
            status="block",
            reason="Proxy username is configured without a password.",
            details={"host": proxy.host, "port": proxy.port, "has_username": True, "has_password": False},
        )
    return RuleResult(
        id="R11_PROXY_CONFIG_INTEGRITY",
        name="Proxy Configuration & Credential Integrity",
        status="pass",
        reason=f"Upstream {proxy.scheme}://{proxy.host}:{proxy.port} configured for fail-closed local relay.",
        details={"scheme": proxy.scheme, "host": proxy.host, "port": proxy.port, "auth": bool(proxy.username)},
    )


def _r12_engine_compat(identity: IdentitySpec, engine: str) -> RuleResult:
    ua_l = identity.user_agent.lower()
    if engine == "camoucat" and "firefox/" not in ua_l:
        return RuleResult(
            id="R12_ENGINE_COMPATIBILITY",
            name="Identity vs Browser Engine Compatibility",
            status="block",
            reason="Camoucat is a Firefox-based engine and requires a Firefox User-Agent to avoid TLS/JS mismatch.",
            details={"engine": engine, "user_agent": identity.user_agent},
        )
    if engine == "clearcote" and "chrome/" not in ua_l:
        return RuleResult(
            id="R12_ENGINE_COMPATIBILITY",
            name="Identity vs Browser Engine Compatibility",
            status="block",
            reason="Clearcote is a Chromium-based engine and requires a Chromium/Chrome User-Agent.",
            details={"engine": engine, "user_agent": identity.user_agent},
        )
    return RuleResult(
        id="R12_ENGINE_COMPATIBILITY",
        name="Identity vs Browser Engine Compatibility",
        status="pass",
        reason=f"Identity User-Agent matches browser engine '{engine}'.",
        details={"engine": engine},
    )


def validate_profile_consistency(
    identity: IdentitySpec,
    engine: str = "camoucat",
    proxy: ProxyConfigPublic | ProxyConfigInput | None = None,
    geoip: GeoIPResult | None = None,
    profile_id: str | None = None,
) -> ValidationReport:
    proxy_enabled = bool(proxy and proxy.enabled)
    rules: list[RuleResult] = [
        _r01_ua_uach(identity),
        _r02_ua_platform(identity),
        _r03_os_fonts(identity),
        _r04_os_gpu_webgl(identity),
        _r05_screen_geometry(identity),
        _r06_window_bounds(identity),
        _r07_hardware(identity),
        _r08_timezone_geoip(identity, geoip),
        _r09_locale_language(identity, geoip),
        _r10_webrtc_policy(identity, proxy_enabled),
        _r11_proxy_integrity(proxy),
        _r12_engine_compat(identity, engine),
    ]
    pass_count = sum(1 for r in rules if r.status == "pass")
    warn_count = sum(1 for r in rules if r.status == "warn")
    block_count = sum(1 for r in rules if r.status == "block")

    overall: RuleStatus = "block" if block_count > 0 else ("warn" if warn_count > 0 else "pass")
    return ValidationReport(
        profile_id=profile_id,
        can_launch=(block_count == 0),
        overall_status=overall,
        pass_count=pass_count,
        warn_count=warn_count,
        block_count=block_count,
        rules=rules,
    )
