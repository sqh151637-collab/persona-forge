# Phase 3 Plan — Isolated ARM64 Deployment on `us-oracle`

## Milestone 1 — Read-Only Inspection & Baseline Docs
- **Deliverable**: Batched read-only SSH inspection of `us-oracle`; create `doc/phase3/{CONTEXT,PLAN,DECISIONS,STATE}.md`.
- **Check**: All host facts captured; zero writes on `us-oracle`.

## Milestone 2 — Code Hardening & Deployment Assets
- **Deliverable**:
  - Configurable concurrency limit (`PERSONA_FORGE_MAX_CONCURRENT`, default `3`, HTTP `429` when exceeded, exposed in `/api/health`) + unit tests.
  - `deploy/Dockerfile` (multi-arch `amd64`/`arm64`, Debian 12 bookworm, Xvfb+x11vnc+websockify+noVNC + browser runtime libs).
  - `deploy/docker-compose.yml` (isolated bridge network, `127.0.0.1:8787:8787`, mandatory `PERSONA_FORGE_TOKEN`, `max_concurrent=2`, `mem_limit: 4g`, `shm_size: 1gb`).
  - `deploy/backup.sh` (SQLite online backup API + keyfile + profiles, `0600`, 7-backup retention) & `deploy/restore.sh` (supports `--target-dir` verification).
  - `doc/deployment-us-oracle.md` runbook.
- **Check**: Local `pytest -v` passes 100% (Phase 1 + Phase 2 + concurrency cap tests); pushed to `origin/main`.

## Milestone 3 — Isolated Deployment on `us-oracle` (`/opt/persona-forge`)
- **Deliverable**: Clone repo into `/opt/persona-forge`, generate `0600` `.env` with random `PERSONA_FORGE_TOKEN`, build ARM64 image, start container, install & verify ARM64 browser engine binaries (Clearcote & Camoucat).
- **Check**: Container healthy on `127.0.0.1:8787`, at least one (ideally both) ARM64 engine reports `available: true`.

## Milestone 4 — Live ARM64 Acceptance, Backup/Restore Drill & Host Zero-Impact Audit
- **Deliverable**:
  - Verify `127.0.0.1:8787` loopback-only bind, `401` without token / `200` with token.
  - Run live ARM64 browser audit (`POST /api/profiles/{id}/audit`), verify Worker/iframe consistency, fail-closed proxy, and concurrency cap (`429`).
  - Execute `deploy/backup.sh` and `deploy/restore.sh --target-dir /tmp/pf-restore-verify` with SQLite `PRAGMA integrity_check = ok`.
  - Confirm `timedatectl`, all 16 pre-existing containers, RAM/disk, and container logs (zero secret leaks).
- **Check**: Update `doc/phase3/STATE.md`, commit, rebase, and push to `origin/main`.
