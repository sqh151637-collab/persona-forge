# Interfaces & Contracts (v0.2)

## 1. `EngineAdapter` Interface

```python
class EngineAdapter(ABC):
    name: str
    display_name: str
    browser_family: str  # "firefox" | "chromium"
    license_name: str
    supported_arches: tuple[str, ...]

    def status(self) -> EngineStatus: ...
    def install(self) -> EngineStatus: ...
    async def launch(self, req: EngineLaunchRequest) -> LaunchedSession: ...
    async def stop(self, session: LaunchedSession) -> None: ...
```

Active adapters in v0.2:
- `camoucat` — Firefox (MPL-2.0), Linux x64 + ARM64
- `clearcote` — Chromium (BSD-3-Clause), Linux x64 + ARM64, Windows x64, macOS ARM64

## 2. Local Audit JSON Report Schema

```json
{
  "profile_id": "pf-1234abcd",
  "engine": "camoucat",
  "navigator": { "userAgent": "...", "platform": "...", "hardwareConcurrency": 8 },
  "ua_ch": { "supported": true, "platform": "Windows" },
  "screen": { "width": 1920, "height": 1080, "devicePixelRatio": 1.0 },
  "webgl": { "unmaskedVendor": "...", "unmaskedRenderer": "..." },
  "canvas": { "supported": true, "hash": "<sha256>" },
  "audio": { "supported": true, "hash": "<sha256>" },
  "fonts": { "probed": 12, "detected": ["..."] },
  "intl": { "timeZone": "America/New_York", "locale": "en-US" },
  "webrtc": { "non_proxied_udp_blocked": true, "host_ips_leaked": [] },
  "worker": { "userAgent": "...", "platform": "...", "timeZone": "..." },
  "iframe": { "userAgent": "...", "platform": "...", "timeZone": "..." },
  "consistency": { "worker_matches": true, "iframe_matches": true, "mismatches": [] },
  "stability_diff": { "has_baseline": true, "stable": true, "changed_fields": [] }
}
```

## 3. Cookie Import / Export API

- `GET /api/profiles/{id}/cookies?format=json|netscape`
- `POST /api/profiles/{id}/cookies/import` with `{"format": "json"|"netscape", "data": ...}`

## 4. Server Mode Launch Contract

- `POST /api/profiles/{id}/launch` with `{"mode": "server"}`
- Allocates isolated `Xvfb :N`, loopback `x11vnc`, and `websockify` serving `/usr/share/novnc`.
- Returns `runtime.display`, `runtime.novnc_port`, and `runtime.novnc_url`.
- `POST /api/profiles/{id}/stop` terminates all display processes cleanly.
