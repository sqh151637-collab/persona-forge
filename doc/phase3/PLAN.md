# Phase 3 Plan — us-oracle Isolated Deployment (v1)

Riskiest unknown tackled first: ARM64 (`linux/aarch64`) browser engine binary compatibility inside a Debian 12 (`python:3.13-slim-bookworm`) container on Ubuntu 20.04 host.

## Milestone 1 — Read-Only Inspection & OPUS Docs [DONE]
- **Deliverable**: Read-only host audit + `doc/phase3/{CONTEXT,PLAN,DECISIONS,STATE}.md`.
- **Verification**: Measured OS, kernel, arch, RAM/disk, Docker/Compose, port availability (`8787`, `35000-35999`), timezone/NTP, and all 16 existing containers.

## Milestone 2 — Concurrency Cap & Deployment Assets [DONE — `9166b21`]
- **Deliverable**:
  - Configurable concurrency cap (`max_concurrent_profiles`, default `3`, env `PERSONA_FORGE_MAX_CONCURRENT`, HTTP `429` on overflow, exposed in `/api/health`).
  - `deploy/Dockerfile` (multi-arch `amd64`/`arm64`), `deploy/docker-compose.yml` (loopback `127.0.0.1:8787:8787`, `mem_limit: 4g`, `cpus: 1.5`, `shm_size: 1gb`, `PERSONA_FORGE_MAX_CONCURRENT=2`), `deploy/backup.sh`, `deploy/restore.sh`, `doc/deployment-us-oracle.md`.
- **Verification**: `PYTHONPATH=src .venv/bin/pytest -v` — **16/16 passed**.

## Milestone 3 — Isolated ARM64 Deployment on `us-oracle` [DONE]
- **Deliverable**: `/opt/persona-forge` repo clone, `0600 .env` with random `PERSONA_FORGE_TOKEN`, ARM64 Docker image build, running `persona-forge` container, native `clearcote` + `camoucat` ARM64 engine installation.
- **Verification**: `GET /api/engines` reports both `clearcote` (`v0.1.0-pre.26`) and `camoucat` (`159.0-beta.48`) `available: true` on `linux/aarch64`, and Server Mode `ready: true`.

## Milestone 4 — Live ARM64 Acceptance & Backup/Restore Drill [DONE — `1b01b67`]
- **Deliverable**:
  1. Loopback-only bind + Bearer token auth verified (`401` unauth, `200` auth).
  2. Real ARM64 audits passed for both `clearcote` and `camoucat` (UA, timezone, Worker/iframe consistency, WebRTC blocked).
  3. Fail-closed proxy probe and concurrency cap (`2/2` -> HTTP `429`) verified.
  4. Online backup (`deploy/backup.sh`) + non-destructive restore (`deploy/restore.sh`) verified (`PRAGMA integrity_check = ok`, `0600` permissions).
  5. Zero-secret log audit + zero-impact host audit (`Etc/UTC`, NTP active, all 16 pre-existing containers untouched).
