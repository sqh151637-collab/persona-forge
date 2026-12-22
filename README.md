# persona-forge

**Consistency-first, open-source anti-detect / fingerprint browser orchestration platform (v0.2).**

`persona-forge` separates **declarative browser identity** from **browser engine execution**, validating cross-surface coherence before a browser ever starts and isolating every running profile behind its own fail-closed local proxy relay.

## Core Design Principles

1. **Explainable Consistency Engine**: Every profile owns a deterministic, seed-generated `identity.yaml` / `identity.json`. Before launch, 12 explicit rules (`R01`–`R12`) verify coherence across User-Agent, UA-CH, platform, OS fonts, WebGL GPU, screen geometry, window bounds, hardware specs, timezone/GeoIP, locale/Accept-Language, WebRTC leak policy, proxy integrity, and engine compatibility. Every rule emits `pass | warn | block` with a human-readable explanation; any `block` prevents launch.
2. **Pluggable `EngineAdapter` (Linux x64 + ARM64)**:
   - **Camoucat** (Firefox, MPL-2.0, Linux x64 & ARM64)
   - **Clearcote** (Chromium, BSD-3-Clause, Linux x64 & ARM64, Windows x64, macOS ARM64)
3. **Per-Profile Fail-Closed Local Proxy Relay (`127.0.0.1:<port>`)**: Upstream HTTP/HTTPS/SOCKS5 credentials are encrypted at rest (Fernet + local `0600` key file) and decrypted in memory only inside the local relay. Credentials never appear in browser CLI args, environment variables, or logs. If the upstream proxy drops or is unreachable, the relay returns `502 Bad Gateway` and never falls back to a direct connection.
4. **Built-In Reproducible Local Audit & Cross-Restart Stability**: Built-in `/audit` page collects `navigator`, UA-CH, `screen`, WebGL, Canvas SHA-256, AudioContext hash, fonts, `Intl`, WebRTC non-proxied UDP leak check, plus **Web Worker & same-origin iframe consistency**, and diffs against baselines or immediate restarts.
5. **Cookie Import/Export & Local + Server Mode (Xvfb + noVNC)**: Portable JSON & Netscape cookie jar import/export (zero log leakage) and dual launch modes (`local` or `server` with per-profile `Xvfb` + `x11vnc` + `websockify`/noVNC remote viewer).
6. **Strict Security Defaults**:
   - Dedicated `user-data-dir` per profile (complete cookie/storage/cache isolation).
   - WebRTC non-proxied UDP disabled by default.
   - Server binds strictly to `127.0.0.1:8787` by default. Binding to a non-loopback address (e.g., `0.0.0.0`) requires an API token (`--token` or `PERSONA_FORGE_TOKEN`) and refuses to start without one.
   - Structured JSONL logging with an active secret-redaction filter (passwords, tokens, cookies, and proxy credentials are scrubbed).

## Quickstart (Single Command)

```bash
./persona-forge serve
```

Open `http://127.0.0.1:8787` in your browser.

### Engine Installation Helper

```bash
./persona-forge engines
./persona-forge engines install camoucat
./persona-forge engines install clearcote
```

## CLI Reference

```bash
./persona-forge profile create --name "us-chromium-1" --engine clearcote --seed "seed-alpha-01" --os windows --timezone America/New_York
./persona-forge profile list
./persona-forge profile validate <profile_id>
./persona-forge profile audit <profile_id> --compare-restart
./persona-forge profile cookies-export <profile_id> --format json --out cookies.json
./persona-forge profile cookies-import <profile_id> --format netscape --file cookies.txt
./persona-forge profile launch <profile_id> --mode server
./persona-forge profile delete <profile_id>
```

## REST API Overview

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Service health, bind mode, and Xvfb/noVNC server-mode capabilities |
| `GET` | `/api/engines` | Pluggable engine adapter availability (Camoucat + Clearcote) |
| `GET` | `/audit` | Built-in reproducible local audit page (Worker + iframe + WebRTC + Canvas/Audio) |
| `GET / POST` | `/api/profiles` | List or create profiles |
| `GET / PUT / DELETE` | `/api/profiles/{id}` | Inspect, update, or delete profile |
| `POST` | `/api/profiles/{id}/validate` | Run 12-rule consistency validator |
| `POST` | `/api/profiles/{id}/probe-proxy` | Probe exit IP & GeoIP suggestions through fail-closed relay |
| `POST` | `/api/profiles/{id}/launch` | Launch profile in `local` or `server` (Xvfb+noVNC) mode |
| `POST` | `/api/profiles/{id}/stop` | Stop browser, local proxy relay, and Xvfb/noVNC processes |
| `POST` | `/api/profiles/{id}/audit` | Run automated local audit (optional `compare_restart: true`) |
| `GET` | `/api/profiles/{id}/audits` | List saved audit reports (`/audits/latest` for latest JSON) |
| `GET` | `/api/profiles/{id}/cookies` | Export profile cookies (`?format=json\|netscape`) |
| `POST` | `/api/profiles/{id}/cookies/import` | Import cookies into isolated profile storage |

## Documentation

- [Architecture Overview](doc/architecture.md)
- [Interfaces & API Specification](doc/interfaces.md)
- [ADR 001: Consistency-First Declarative Identity](doc/adr/001-consistency-first-declarative-identity.md)
- [ADR 002: Per-Profile Fail-Closed Local Proxy Relay](doc/adr/002-per-profile-local-proxy-relay-fail-closed.md)
- [ADR 003: Pluggable EngineAdapter (Camoucat / Clearcote)](doc/adr/003-pluggable-engine-adapter-camoucat-clearcote.md)
- [ADR 004: Local Audit, Cookie Portability, and Xvfb+noVNC Server Mode](doc/adr/004-reproducible-local-audit-and-server-mode.md)

## License

MIT License. See [LICENSE](LICENSE).
