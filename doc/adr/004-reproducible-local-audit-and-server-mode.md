# ADR 004: Built-In Local Audit, Cookie Portability, and Xvfb+noVNC Server Mode

## Status
Accepted (Phase 2 / v0.2)

## Context
To verify fingerprint coherence without relying on third-party external websites (which can rate-limit, change DOM, or leak operator IP), `persona-forge` needs a deterministic, offline-capable local audit surface that checks main-window, Web Worker, and iframe consistency as well as cross-restart stability. Operators also need portable cookie import/export (JSON & Netscape formats) and remote visual browser access on headless Linux servers (including ARM64 cloud VMs).

## Decision
1. **Local Audit Server & Page**: Serve `/audit`, `/audit/frame`, and `/audit/worker.js` directly from `persona-forge` and an ephemeral loopback server during automated audit runs. Compare Worker & iframe properties against the main window and diff core signals against previous audit baselines or immediate restart passes.
2. **Cookie Codec with Secret Registry**: Support JSON and Netscape cookie jar import/export while registering every cookie value with `secret_registry` so cookies never appear in logs.
3. **Per-Profile Xvfb + x11vnc + websockify/noVNC**: In `server` launch mode, spawn an isolated `Xvfb` display, bind `x11vnc` strictly to `127.0.0.1`, serve noVNC via `websockify`, and tear down all three processes cleanly on profile stop.
