# Phase 3 Architectural Decisions

## D1: Docker Compose vs systemd on Host
- **Decision**: Docker Compose (`python:3.13-slim-bookworm`) in `/opt/persona-forge`.
- **Rationale**: Host is Ubuntu 20.04 (`glibc 2.31`, Python 3.8). Containerizing on Debian 12 provides Python 3.13 + modern glibc for native ARM64 Chromium/Firefox binaries without touching host packages or libraries, and enforces hard cgroup limits (`mem_limit: 4g`, `cpus: 1.5`, `shm_size: 1gb`).
- **Reversibility**: High (`docker compose down` cleanly removes runtime; data remains in `/opt/persona-forge/data`).

## D2: Concurrency Cap Default
- **Decision**: Code default `max_concurrent_profiles=3`; `us-oracle` Compose default `PERSONA_FORGE_MAX_CONCURRENT=2`.
- **Rationale**: `us-oracle` has 2 vCPU and 12 GiB RAM (0 swap) shared with 16 existing services. Capping at 2 concurrent browsers prevents CPU starvation or OOM while keeping `429 Too Many Requests` explicit and operator-configurable via `.env`.

## D3: Network Exposure (Loopback-Only + SSH Tunnel)
- **Decision**: Bind `127.0.0.1:8787:8787` on host + mandatory `PERSONA_FORGE_TOKEN` in `0600 .env`. Zero public ports or Nginx vhosts in Phase 3 v1.
- **Rationale**: Minimizes attack surface while giving immediate full Web UI + API access over `ssh -L 8787:127.0.0.1:8787 ubuntu@129.146.113.81`. Public exposure via Nginx + TLS can be added later only upon explicit user approval.

## D4: Backup Strategy for Container-Owned `0600` Keyfile
- **Decision**: `deploy/backup.sh` uses Python `sqlite3.Connection.backup()` for consistent online SQLite snapshots. When `master.key` is container-owned `0600` (`root:root`) and not readable by host user `ubuntu`, `backup.sh` streams the online backup + `master.key` + `profiles/` archive via `docker exec -i persona-forge` directly into a `0600` archive in `/opt/persona-forge/backups/` (retaining latest 7).
- **Rationale**: Avoids needing host `sudo` or weakening `master.key` permissions, while keeping backups atomic and operator-owned.
