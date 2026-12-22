# Architecture Overview

## System Boundaries

`persona-forge` is organized into six decoupled layers:

1. **Declarative Identity & Consistency Engine (`persona_forge.identity`)**
   - Deterministic seed generator producing a self-consistent `IdentitySpec` saved to each profile's directory as both `identity.yaml` and `identity.json`.
   - 12-rule explainable validator (`R01`–`R12`) producing `ValidationReport` with `pass`, `warn`, and `block` verdicts.
2. **Persistence & Secret Storage (`persona_forge.storage`, `persona_forge.crypto`)**
   - SQLite database storing profile metadata, encrypted proxy credentials, validation snapshots, and runtime state.
   - Local Fernet keyfile (`0600` permissions) encrypting proxy passwords at rest.
   - Isolated per-profile filesystem directory: `<data_dir>/profiles/<profile_id>/user-data-dir`.
3. **Per-Profile Local Proxy Relay (`persona_forge.proxy`)**
   - Asyncio HTTP/HTTPS local proxy bound strictly to `127.0.0.1:<port>`.
   - Translates local unauthenticated proxy requests from the browser into authenticated upstream HTTP/HTTPS or SOCKS5 connections.
   - Strictly fail-closed: upstream failures return `502 Bad Gateway` and close the client socket without ever dialing the destination directly.
4. **Pluggable Engine Adapters (`persona_forge.engines`)**
   - Abstract `EngineAdapter` contract decouples profile orchestration from browser binaries.
   - Phase 1 implements `CamoucatAdapter` (Firefox, MPL-2.0) with native fingerprint injection, persistent `user-data-dir`, and WebRTC non-proxied UDP blocking.
   - Phase 2 extends the registry with `ClearcoteAdapter` (Chromium, BSD-3-Clause).
5. **Orchestration Manager (`persona_forge.manager`)**
   - Coordinates CRUD, pre-launch validation gate, relay startup/teardown, and engine lifecycle.
6. **Control Plane (`persona_forge.api`, `persona_forge.cli`)**
   - FastAPI REST API + single-page Web UI + CLI sharing the exact same manager layer.
   - Loopback-by-default security model with mandatory bearer/header token authentication for non-loopback binds.

## Launch Lifecycle

```
Client (UI / API / CLI)
   │
   ▼
ProfileManager.launch_profile(id)
   │
   ├─► 1. Load Profile + IdentitySpec + Encrypted ProxyConfig from SQLite
   ├─► 2. Run ConsistencyValidator (12 rules)
   │       └─► Any status == "block" -> Abort launch with structured ValidationReport
   ├─► 3. If ProxyConfig enabled -> Decrypt password in memory, start LocalProxyRelay on 127.0.0.1:<ephemeral_port>
   ├─► 4. Invoke EngineAdapter.launch(profile, identity, user_data_dir, relay_url)
   │       └─► Browser receives ONLY http://127.0.0.1:<port> (zero upstream credentials)
   └─► 5. Persist RunningState (PID/relay_port/started_at) in SQLite
```
