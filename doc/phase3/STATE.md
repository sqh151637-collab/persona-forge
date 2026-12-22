# Phase 3 State — us-oracle Isolated Deployment

- **Last updated**: 2026-12-22 23:38 UTC+8 (15:38 UTC)
- **Overall Status**: COMPLETED (Phase 3 v1 — Loopback-only production deployment verified)
- **Current Milestone**: Milestone 4 — Live ARM64 Acceptance Verification & Backup/Restore Drill (DONE)

## Milestone Progress
- [x] **Milestone 1**: Read-Only Inspection of `us-oracle` & OPUS MODE docs (`CONTEXT.md`, `PLAN.md`, `DECISIONS.md`, `STATE.md`)
- [x] **Milestone 2**: Concurrency cap (`PERSONA_FORGE_MAX_CONCURRENT`, HTTP 429) + `deploy/` assets + `doc/deployment-us-oracle.md` + 16/16 local pytest pass (`9166b21`)
- [x] **Milestone 3**: Isolated ARM64 Docker deployment in `/opt/persona-forge` + both ARM64 engines installed (`clearcote` + `camoucat`)
- [x] **Milestone 4**: Live ARM64 audits, fail-closed proxy check, concurrency 429 check, online backup/restore drill (`1b01b67`), zero-secret log audit, and host zero-impact audit

## Verified Production Snapshot (`us-oracle`, 2026-12-22 23:36 UTC+8)
- **Container**: `persona-forge` — `Up (healthy)`, `127.0.0.1:8787->8787/tcp`, isolated bridge `persona_forge_net`, limits `mem_limit: 4g`, `cpus: 1.5`, `shm_size: 1gb`.
- **Security**:
  - `ss -tulpn` confirmed ONLY `127.0.0.1:8787` listening (zero public bind).
  - `GET /api/health` -> `200`; `GET /api/profiles` without token -> `401`; with Bearer token -> `200`.
  - `/opt/persona-forge/.env` permissions `0600`; zero tokens/passwords in container or file logs.
- **ARM64 Engines (Native `linux/aarch64`)**:
  - `clearcote` (Chromium): **READY** — `v0.1.0-pre.26` (`151.0.7922.108`), live audit verified (`ua_has_chrome=True`, `tz=America/New_York`, `worker_matches=True`, `iframe_matches=True`, `webrtc_blocked=True`).
  - `camoucat` (Firefox): **READY** — `159.0-beta.48`, live audit verified (`ua_has_firefox=True`, `tz=Europe/London`, `worker_matches=True`, `iframe_matches=True`, `webrtc_blocked=True`).
  - Server Mode (`Xvfb` + `x11vnc` + `websockify` + `noVNC`): **READY**.
- **Guardrails**:
  - Fail-closed proxy probe (`127.0.0.1:19999`): `ok=False` (`Proxy probe failed (fail-closed): HTTPStatusError`).
  - Concurrency cap (`PERSONA_FORGE_MAX_CONCURRENT=2`): 3rd concurrent launch returned HTTP `429` (`Concurrency limit reached: 2/2 profiles running. Stop another profile first.`).
- **Backup & Restore Drill**:
  - `deploy/backup.sh /opt/persona-forge` produced `0600` archive `/opt/persona-forge/backups/persona-forge-backup-20261222T153637Z.tar.gz` (online SQLite backup via `docker exec`).
  - `deploy/restore.sh <archive> --target-dir /tmp/pf-restore-verify` passed `PRAGMA integrity_check = ok` with `0600 master.key`; temporary dir removed.
- **Host Zero-Impact**:
  - Timezone `Etc/UTC`, NTP `active`, clock synchronized `yes`.
  - RAM: `3.2Gi` used / `8.1Gi` available of `11Gi` (`0B` swap).
  - Disk `/`: `47G` used / `50G` free (`49%` of `97G`).
  - All 16 pre-existing containers remain untouched and healthy.

## Optional Follow-up (Awaiting Explicit User Confirmation)
- Public domain / Nginx reverse proxy vhost (kept disabled by design in Phase 3 v1; use SSH tunnel `ssh -L 8787:127.0.0.1:8787 ubuntu@129.146.113.81` for now).
