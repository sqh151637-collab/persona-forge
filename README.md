# persona-forge

**Consistency-first, open-source anti-detect / fingerprint browser orchestration platform.**

`persona-forge` separates **declarative browser identity** from **browser engine execution**, validating cross-surface coherence before a browser ever starts and isolating every running profile behind its own fail-closed local proxy relay.

## Core Design Principles

1. **Explainable Consistency Engine**: Every profile owns a deterministic, seed-generated `identity.yaml` / `identity.json`. Before launch, 12 explicit rules verify coherence across User-Agent, UA-CH, platform, OS fonts, WebGL GPU, screen geometry, window bounds, hardware specs, timezone/GeoIP, locale/Accept-Language, WebRTC leak policy, proxy integrity, and engine compatibility. Every rule emits `pass | warn | block` with a human-readable explanation; any `block` prevents launch.
2. **Pluggable `EngineAdapter`**: Engine-agnostic orchestration. Phase 1 ships with **Camoucat** (Firefox, MPL-2.0, Linux x64 & ARM64). Phase 2 adds **Clearcote** (Chromium, BSD-3-Clause) and optional x86 `fingerprint-chromium`.
3. **Per-Profile Fail-Closed Local Proxy Relay (`127.0.0.1:<port>`)**: Upstream HTTP/HTTPS/SOCKS5 credentials are encrypted at rest (Fernet + local `0600` key file) and decrypted in memory only inside the local relay. Credentials never appear in browser CLI args, environment variables, or logs. If the upstream proxy drops or is unreachable, the relay returns `502 Bad Gateway` and never falls back to a direct connection.
4. **Strict Isolation & Security Defaults**:
   - Dedicated `user-data-dir` per profile (complete cookie/storage/cache isolation).
   - WebRTC non-proxied UDP disabled by default.
   - Server binds strictly to `127.0.0.1:8787` by default. Binding to a non-loopback address (e.g., `0.0.0.0`) requires an API token (`--token` or `PERSONA_FORGE_TOKEN`) and refuses to start without one.
   - Structured JSONL logging with an active secret-redaction filter (passwords, tokens, cookies, and proxy credentials are scrubbed).

## Quickstart (Single Command)

```bash
./persona-forge serve
```

Open `http://127.0.0.1:8787` in your browser.

### Optional Flags

```bash
# Custom port / data directory
./persona-forge serve --host 127.0.0.1 --port 8787 --data-dir ./data

# Non-loopback binding (requires token)
PERSONA_FORGE_TOKEN="your-strong-secret" ./persona-forge serve --host 0.0.0.0 --port 8787
```

## CLI Reference

```bash
./persona-forge engines
./persona-forge profile create --name "us-research-1" --seed "seed-alpha-01" --os windows --timezone America/New_York
./persona-forge profile list
./persona-forge profile get <profile_id>
./persona-forge profile validate <profile_id>
./persona-forge profile probe <profile_id>
./persona-forge profile launch <profile_id> --headless
./persona-forge profile stop <profile_id>
./persona-forge profile delete <profile_id>
```

## REST API Overview

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Service health & bind mode |
| `GET` | `/api/engines` | Pluggable engine adapter availability |
| `GET` | `/api/profiles` | List all profiles with latest validation & runtime state |
| `POST` | `/api/profiles` | Create profile (seed-generated or custom identity + optional proxy) |
| `POST` | `/api/profiles/preview-seed` | Preview deterministic identity + consistency report without saving |
| `GET` | `/api/profiles/{id}` | Full profile detail, `identity.yaml`, validation report, runtime state |
| `PUT` | `/api/profiles/{id}` | Update profile name, identity, or proxy config |
| `DELETE` | `/api/profiles/{id}` | Stop (if running) and delete profile & isolated directory |
| `POST` | `/api/profiles/{id}/validate` | Run explainable consistency engine & persist snapshot |
| `POST` | `/api/profiles/{id}/probe-proxy` | Probe exit IP & GeoIP suggestions through the profile's upstream proxy |
| `POST` | `/api/profiles/{id}/launch` | Run pre-launch gate, start local fail-closed proxy relay, launch browser |
| `POST` | `/api/profiles/{id}/stop` | Stop browser session & shut down local proxy relay |

## Documentation

- [Architecture Overview](doc/architecture.md)
- [Interfaces & API Specification](doc/interfaces.md)
- [ADR 001: Consistency-First Declarative Identity](doc/adr/001-consistency-first-declarative-identity.md)
- [ADR 002: Per-Profile Fail-Closed Local Proxy Relay](doc/adr/002-per-profile-local-proxy-relay-fail-closed.md)
- [ADR 003: Pluggable EngineAdapter (Camoucat / Clearcote)](doc/adr/003-pluggable-engine-adapter-camoucat-clearcote.md)

## License

MIT License. See [LICENSE](LICENSE).
