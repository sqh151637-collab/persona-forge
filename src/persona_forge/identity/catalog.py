from __future__ import annotations

from dataclasses import dataclass

from persona_forge.models import OSName


@dataclass(frozen=True)
class ScreenPreset:
    width: int
    height: int
    avail_width: int
    avail_height: int
    dpr: float


@dataclass(frozen=True)
class GPUPreset:
    vendor: str
    renderer: str


@dataclass(frozen=True)
class TimezoneLocalePreset:
    timezone: str
    locale: str
    languages: tuple[str, ...]
    country_code: str


# Real Camoucat-recorded WebGL pairs per OS (verified against camoucore.camoucat.webgl)
GPU_CATALOG: dict[OSName, tuple[GPUPreset, ...]] = {
    "windows": (
        GPUPreset(
            "Google Inc. (NVIDIA)",
            "ANGLE (NVIDIA, NVIDIA GeForce GTX 980 Direct3D11 vs_5_0 ps_5_0), or similar",
        ),
        GPUPreset(
            "Google Inc. (Intel)",
            "ANGLE (Intel, Intel(R) Arc(TM) A750 Graphics Direct3D11 vs_5_0 ps_5_0), or similar",
        ),
        GPUPreset(
            "Google Inc. (Intel)",
            "ANGLE (Intel, Intel(R) HD Graphics Direct3D11 vs_5_0 ps_5_0), or similar",
        ),
        GPUPreset(
            "Google Inc. (AMD)",
            "ANGLE (AMD, Radeon R9 200 Series Direct3D11 vs_5_0 ps_5_0), or similar",
        ),
    ),
    "macos": (
        GPUPreset("Apple", "Apple M1, or similar"),
        GPUPreset("Intel Inc.", "Intel(R) HD Graphics, or similar"),
        GPUPreset("ATI Technologies Inc.", "Radeon R9 200 Series, or similar"),
    ),
    "linux": (
        GPUPreset("NVIDIA Corporation", "GeForce GTX 980, or similar"),
        GPUPreset("Intel", "Intel(R) HD Graphics 400, or similar"),
        GPUPreset("AMD", "Radeon HD 3200 Graphics, or similar"),
        GPUPreset("Intel Open Source Technology Center", "Intel(R) HD Graphics, or similar"),
    ),
}

FONT_CATALOG: dict[OSName, tuple[str, ...]] = {
    "windows": (
        "Segoe UI",
        "Arial",
        "Calibri",
        "Cambria",
        "Consolas",
        "Georgia",
        "Tahoma",
        "Times New Roman",
        "Trebuchet MS",
        "Verdana",
    ),
    "macos": (
        "SF Pro Display",
        "SF Pro Text",
        "Helvetica Neue",
        "Helvetica",
        "Arial",
        "Menlo",
        "Monaco",
        "Georgia",
        "Times New Roman",
        "Avenir",
    ),
    "linux": (
        "DejaVu Sans",
        "DejaVu Serif",
        "DejaVu Sans Mono",
        "Liberation Sans",
        "Liberation Serif",
        "Liberation Mono",
        "Ubuntu",
        "Noto Sans",
        "FreeSans",
    ),
}

# Exclusive OS font markers used by consistency validator R03
WINDOWS_ONLY_FONTS = frozenset({"segoe ui", "calibri", "cambria", "consolas", "segoe ui symbol"})
MACOS_ONLY_FONTS = frozenset({"sf pro display", "sf pro text", "menlo", "monaco", "avenir", "apple chancery"})
LINUX_ONLY_FONTS = frozenset({"dejavu sans", "liberation sans", "ubuntu", "freesans", "cantarell"})

SCREEN_CATALOG: dict[OSName, tuple[ScreenPreset, ...]] = {
    "windows": (
        ScreenPreset(1920, 1080, 1920, 1040, 1.0),
        ScreenPreset(2560, 1440, 2560, 1400, 1.25),
        ScreenPreset(1536, 864, 1536, 824, 1.25),
        ScreenPreset(1366, 768, 1366, 728, 1.0),
    ),
    "macos": (
        ScreenPreset(1440, 900, 1440, 875, 2.0),
        ScreenPreset(1512, 982, 1512, 950, 2.0),
        ScreenPreset(1680, 1050, 1680, 1025, 2.0),
        ScreenPreset(2560, 1440, 2560, 1415, 2.0),
    ),
    "linux": (
        ScreenPreset(1920, 1080, 1920, 1052, 1.0),
        ScreenPreset(2560, 1440, 2560, 1412, 1.0),
        ScreenPreset(1600, 900, 1600, 872, 1.0),
    ),
}

HARDWARE_COMBOS: tuple[tuple[int, int], ...] = (
    (4, 8),
    (6, 8),
    (8, 8),
    (8, 16),
    (12, 16),
    (16, 32),
)

TIMEZONE_LOCALE_CATALOG: tuple[TimezoneLocalePreset, ...] = (
    TimezoneLocalePreset("America/New_York", "en-US", ("en-US", "en"), "US"),
    TimezoneLocalePreset("America/Los_Angeles", "en-US", ("en-US", "en"), "US"),
    TimezoneLocalePreset("America/Chicago", "en-US", ("en-US", "en"), "US"),
    TimezoneLocalePreset("Europe/London", "en-GB", ("en-GB", "en"), "GB"),
    TimezoneLocalePreset("Europe/Berlin", "de-DE", ("de-DE", "de", "en-US", "en"), "DE"),
    TimezoneLocalePreset("Europe/Paris", "fr-FR", ("fr-FR", "fr", "en-US", "en"), "FR"),
    TimezoneLocalePreset("Asia/Tokyo", "ja-JP", ("ja-JP", "ja", "en-US", "en"), "JP"),
    TimezoneLocalePreset("Asia/Singapore", "en-SG", ("en-SG", "en"), "SG"),
    TimezoneLocalePreset("Asia/Hong_Kong", "zh-HK", ("zh-HK", "zh", "en-US", "en"), "HK"),
    TimezoneLocalePreset("Australia/Sydney", "en-AU", ("en-AU", "en"), "AU"),
)

COUNTRY_DEFAULT_LOCALE: dict[str, tuple[str, str]] = {
    "US": ("America/New_York", "en-US"),
    "GB": ("Europe/London", "en-GB"),
    "DE": ("Europe/Berlin", "de-DE"),
    "FR": ("Europe/Paris", "fr-FR"),
    "JP": ("Asia/Tokyo", "ja-JP"),
    "SG": ("Asia/Singapore", "en-SG"),
    "HK": ("Asia/Hong_Kong", "zh-HK"),
    "AU": ("Australia/Sydney", "en-AU"),
    "CA": ("America/Toronto", "en-CA"),
    "NL": ("Europe/Amsterdam", "nl-NL"),
    "CN": ("Asia/Shanghai", "zh-CN"),
}

TIMEZONE_TO_PRIMARY_LANG: dict[str, set[str]] = {
    "America/": {"en", "es", "fr", "pt"},
    "Europe/London": {"en"},
    "Europe/Berlin": {"de", "en"},
    "Europe/Paris": {"fr", "en"},
    "Europe/Amsterdam": {"nl", "en"},
    "Asia/Tokyo": {"ja", "en"},
    "Asia/Singapore": {"en", "zh"},
    "Asia/Hong_Kong": {"zh", "en"},
    "Asia/Shanghai": {"zh", "en"},
    "Australia/": {"en"},
}

FIREFOX_VERSION_STRINGS: tuple[str, ...] = ("135.0", "136.0", "137.0")
CHROMIUM_VERSION_STRINGS: tuple[str, ...] = ("134.0.0.0", "135.0.0.0", "136.0.0.0")
