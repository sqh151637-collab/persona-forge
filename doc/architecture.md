# Architecture Overview (v0.2)

## System Boundaries

`persona-forge` is organized into eight decoupled layers:

1. **Declarative Identity & Consistency Engine (`persona_forge.identity`)**
   - Deterministic seed generator producing a self-consistent `IdentitySpec` saved per profile as `identity.yaml` and `identity.json`.
   - 12-rule explainable validator (`R01`–`R12`) producing `ValidationReport` with `pass`, `warn`, and `block` verdicts.
2. **Persistence & Secret Storage (`persona_forge.storage`, `persona_forge.crypto`)**
   - SQLite database storing profile metadata, Fernet-encrypted proxy credentials (`0600` keyfile), validation snapshots, and runtime state.
   - Isolated per-profile filesystem directory: `<data_dir>/profiles/<profile_id>/user-data-dir` + `audits/`.
3. **Per-Profile Local Proxy Relay (`persona_forge.proxy`)**
   - Asyncio HTTP/HTTPS local proxy bound strictly to `127.0.0.1:<port>`.
   - Translates local unauthenticated proxy requests from the browser into authenticated upstream HTTP/HTTPS or SOCKS5 connections.
   - Strictly fail-closed: upstream failures return `502 Bad Gateway` without ever dialing destination hosts directly.
4. **Pluggable Engine Adapters (`persona_forge.engines`)**
   - Abstract `EngineAdapter` contract decouples profile orchestration from browser binaries.
   - `CamoucatAdapter` (Firefox, MPL-2.0, Linux x64 + ARM64).
   - `ClearcoteAdapter` (Chromium, BSD-3-Clause, Linux x64 + ARM64, Windows x64, macOS ARM64) with automatic architecture detection.
5. **Built-In Reproducible Local Audit (`persona_forge.audit`)**
   - Self-contained `/audit` page + `/audit/frame` + `/audit/worker.js` collecting `navigator`, UA-CH, `screen`, WebGL, Canvas SHA-256, AudioContext hash, fonts, `Intl`, WebRTC non-proxied UDP leak check, and Worker/iframe consistency.
   - Cross-restart stability diffing persisted as downloadable JSON reports.
6. **Cookie Portability (`persona_forge.cookies`)**
   - Per-profile JSON and Netscape cookie jar import/export with automatic `secret_registry` registration for zero log leakage.
7. **Server Mode Display Manager (`persona_forge.display`)**
   - Per-profile `Xvfb` + `x11vnc` (loopback-only) + `websockify`/noVNC remote viewer with clean process teardown.
8. **Control Plane (`persona_forge.api`, `persona_forge.cli`)**
   - FastAPI REST API + Web UI v0.2 + CLI sharing `ProfileManager`, loopback-by-default with mandatory token auth for non-loopback binds.
