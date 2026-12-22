# Interfaces & Contracts

## 1. Declarative Identity Schema (`identity.yaml`)

```yaml
schema_version: "1.0"
seed: "seed-alpha-01"
engine: "camoucat"
os: "windows" # windows | macos | linux
user_agent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:136.0) Gecko/20100101 Firefox/136.0"
platform: "Win32"
oscpu: "Windows NT 10.0; Win64; x64"
ua_ch:
  platform: "Windows"
  platform_version: "15.0.0"
  architecture: "x86"
  bitness: "64"
  mobile: false
  brands:
    - brand: "Firefox"
      version: "136"
screen:
  width: 1920
  height: 1080
  avail_width: 1920
  avail_height: 1040
  color_depth: 24
  device_pixel_ratio: 1.0
window:
  outer_width: 1366
  outer_height: 820
  inner_width: 1350
  inner_height: 740
hardware:
  concurrency: 8
  device_memory: 8
  max_touch_points: 0
webgl:
  vendor: "Google Inc. (NVIDIA)"
  renderer: "ANGLE (NVIDIA, NVIDIA GeForce GTX 980 Direct3D11 vs_5_0 ps_5_0), or similar"
fonts:
  - "Segoe UI"
  - "Arial"
  - "Calibri"
  - "Consolas"
  - "Tahoma"
timezone: "America/New_York"
locale: "en-US"
languages:
  - "en-US"
  - "en"
accept_language: "en-US,en;q=0.9"
webrtc_policy: "disable_non_proxied_udp" # disabled | disable_non_proxied_udp | allow_all
```

## 2. `EngineAdapter` Interface

```python
class EngineAdapter(ABC):
    name: str
    browser_family: str  # "firefox" | "chromium"
    license_name: str
    supported_arches: tuple[str, ...]

    def status(self) -> EngineStatus: ...
    async def launch(self, req: EngineLaunchRequest) -> LaunchedSession: ...
    async def stop(self, session: LaunchedSession) -> None: ...
```

## 3. Consistency Rule Output

```json
{
  "id": "R04_OS_GPU_WEBGL_MATCH",
  "name": "OS vs WebGL GPU Coherence",
  "status": "block",
  "reason": "macOS identity cannot use Windows Direct3D11/ANGLE WebGL renderer.",
  "details": { "os": "macos", "vendor": "Google Inc. (NVIDIA)", "renderer": "ANGLE (... Direct3D11 ...)" }
}
```

## 4. Per-Profile Local Proxy Relay Contract

- **Bind address**: Strictly `127.0.0.1:<port>` (OS-assigned ephemeral port or explicit loopback port).
- **Supported upstreams**: `http://`, `https://`, `socks5://`, `socks5h://` with optional username/password.
- **Fail-closed guarantee**: No code path opens a socket to the target host directly; every connection dials only the configured upstream proxy host:port.
