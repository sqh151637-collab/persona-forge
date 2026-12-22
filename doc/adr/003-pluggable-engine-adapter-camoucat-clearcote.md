# ADR 003: Pluggable EngineAdapter (Camoucat & Clearcote)

## Status
Accepted

## Context
Relying on a single closed-source or license-gated browser binary creates vendor lock-in and breaks ARM64 server deployments (such as Oracle Cloud ARM64).

## Decision
Define a minimal `EngineAdapter` abstraction. Implement `CamoucatAdapter` (Firefox, MPL-2.0, Linux x64 + ARM64) in Phase 1, and reserve `ClearcoteAdapter` (Chromium, BSD-3-Clause, Linux x64 + ARM64) for Phase 2.

## Consequences
- Clean separation between profile/identity/proxy orchestration and browser-specific launch APIs.
- Easy to add optional x86-only engines (e.g., `fingerprint-chromium`) without changing core profile management.
