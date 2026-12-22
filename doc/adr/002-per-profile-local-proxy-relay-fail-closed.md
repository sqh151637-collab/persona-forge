# ADR 002: Per-Profile Fail-Closed Local Proxy Relay

## Status
Accepted

## Context
Passing proxy credentials directly via browser flags or extensions leaks secrets into process listings (`ps aux`), browser crash logs, or incompatible Chromium/Firefox auth dialogs. Furthermore, if an upstream proxy fails, naive configurations risk falling back to direct egress and exposing the host IP.

## Decision
Each proxied profile runs an isolated local asyncio proxy relay on `127.0.0.1:<ephemeral_port>`. The browser points only at the unauthenticated local relay. Upstream credentials are decrypted from SQLite strictly in memory inside the relay. The relay never dials target hosts directly and fails closed with `502 Bad Gateway` on upstream failure.

## Consequences
- Zero proxy credentials in browser CLI args, environment variables, or logs.
- Uniform support for HTTP, HTTPS, and SOCKS5 authenticated upstreams across both Firefox (Camoucat) and Chromium (Clearcote) engines.
