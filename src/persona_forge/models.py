from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


OSName = Literal["windows", "macos", "linux"]
EngineName = Literal["camoucat", "clearcote"]
RuleStatus = Literal["pass", "warn", "block"]
WebRTCPolicy = Literal["disabled", "disable_non_proxied_udp", "allow_all"]
ProxyScheme = Literal["http", "https", "socks5", "socks5h"]
LaunchMode = Literal["local", "server"]
CookieFormat = Literal["json", "netscape"]


class BrandVersion(BaseModel):
    brand: str
    version: str


class UACHSpec(BaseModel):
    platform: str
    platform_version: str
    architecture: str = "x86"
    bitness: str = "64"
    mobile: bool = False
    brands: list[BrandVersion] = Field(default_factory=list)


class ScreenSpec(BaseModel):
    width: int
    height: int
    avail_width: int
    avail_height: int
    color_depth: int = 24
    device_pixel_ratio: float = 1.0


class WindowSpec(BaseModel):
    outer_width: int
    outer_height: int
    inner_width: int
    inner_height: int


class HardwareSpec(BaseModel):
    concurrency: int
    device_memory: int
    max_touch_points: int = 0


class WebGLSpec(BaseModel):
    vendor: str
    renderer: str


class IdentitySpec(BaseModel):
    schema_version: str = "1.0"
    seed: str
    engine: EngineName = "camoucat"
    os: OSName
    user_agent: str
    platform: str
    oscpu: str
    ua_ch: UACHSpec
    screen: ScreenSpec
    window: WindowSpec
    hardware: HardwareSpec
    webgl: WebGLSpec
    fonts: list[str]
    timezone: str
    locale: str
    languages: list[str]
    accept_language: str
    webrtc_policy: WebRTCPolicy = "disable_non_proxied_udp"


class ProxyConfigInput(BaseModel):
    enabled: bool = False
    scheme: ProxyScheme = "http"
    host: str = ""
    port: int = 0
    username: str | None = None
    password: str | None = None


class ProxyConfigPublic(BaseModel):
    enabled: bool = False
    scheme: ProxyScheme = "http"
    host: str = ""
    port: int = 0
    username: str | None = None
    has_password: bool = False


class GeoIPResult(BaseModel):
    ok: bool
    exit_ip: str | None = None
    country_code: str | None = None
    country_name: str | None = None
    region: str | None = None
    city: str | None = None
    suggested_timezone: str | None = None
    suggested_locale: str | None = None
    source: str = "none"
    error: str | None = None
    probed_at: str = Field(default_factory=utc_now_iso)


class RuleResult(BaseModel):
    id: str
    name: str
    status: RuleStatus
    reason: str
    details: dict[str, Any] = Field(default_factory=dict)


class ValidationReport(BaseModel):
    profile_id: str | None = None
    can_launch: bool
    overall_status: RuleStatus
    pass_count: int
    warn_count: int
    block_count: int
    rules: list[RuleResult]
    checked_at: str = Field(default_factory=utc_now_iso)


class RuntimeState(BaseModel):
    status: Literal["stopped", "running", "error"] = "stopped"
    engine: str | None = None
    mode: LaunchMode = "local"
    relay_host: str | None = None
    relay_port: int | None = None
    display: str | None = None
    novnc_port: int | None = None
    novnc_url: str | None = None
    headless: bool = True
    started_at: str | None = None
    last_error: str | None = None


class ProfileRecord(BaseModel):
    id: str
    name: str
    notes: str = ""
    engine: EngineName = "camoucat"
    user_data_dir: str
    identity: IdentitySpec
    proxy: ProxyConfigPublic = Field(default_factory=ProxyConfigPublic)
    geoip: GeoIPResult | None = None
    validation: ValidationReport | None = None
    runtime: RuntimeState = Field(default_factory=RuntimeState)
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)


class SeedGenerateRequest(BaseModel):
    seed: str | None = None
    os: OSName | None = None
    engine: EngineName = "camoucat"
    timezone: str | None = None
    locale: str | None = None


class ProfileCreateRequest(BaseModel):
    name: str
    notes: str = ""
    seed: str | None = None
    os: OSName | None = None
    engine: EngineName = "camoucat"
    timezone: str | None = None
    locale: str | None = None
    identity: IdentitySpec | None = None
    proxy: ProxyConfigInput | None = None


class ProfileUpdateRequest(BaseModel):
    name: str | None = None
    notes: str | None = None
    engine: EngineName | None = None
    identity: IdentitySpec | None = None
    proxy: ProxyConfigInput | None = None


class LaunchRequest(BaseModel):
    headless: bool = True
    mode: LaunchMode = "local"
    start_url: str | None = None


class AuditRunRequest(BaseModel):
    compare_restart: bool = False


class CookieImportRequest(BaseModel):
    format: CookieFormat = "json"
    data: Any
