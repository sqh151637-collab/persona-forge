# Phase 3 Architecture Decisions

1. **Docker Compose (`python:3.13-slim-bookworm`) over host systemd**:
   - *Reason*: `us-oracle` runs Ubuntu 20.04 (glibc 2.31, Python 3.8). Containerizing on Debian 12 bookworm ARM64 provides Python 3.13, glibc 2.36, isolated Xvfb/noVNC, explicit memory/shm guardrails (`mem_limit: 4g`, `shm_size: 1gb`), and zero modification to host packages or existing services.
   - *Reversibility*: High — data lives cleanly in `/opt/persona-forge/data`.

2. **Loopback-only publish (`127.0.0.1:8787:8787`) + mandatory `PERSONA_FORGE_TOKEN`**:
   - *Reason*: Never expose a browser orchestration plane publicly without explicit operator approval. Operators access Web UI / API securely over SSH port forwarding (`ssh -L 8787:127.0.0.1:8787 ubuntu@129.146.113.81`).
   - *Reversibility*: High — adding an nginx vhost later requires only user approval and zero app changes.

3. **Default server concurrency cap `PERSONA_FORGE_MAX_CONCURRENT=2` (app default `3`)**:
   - *Reason*: `us-oracle` is 2 vCPU / 12 GiB RAM with 0 swap and 16 existing containers. Capping concurrent running browsers at 2 prevents OOM pressure while keeping headroom for the host.

4. **Online SQLite backup API in `deploy/backup.sh`**:
   - *Reason*: Copying a live SQLite DB file with `tar` risks WAL corruption. Using Python's `sqlite3.Connection.backup()` snapshots a consistent DB copy before archiving with `master.key` and `profiles/`, stored with `chmod 600` and 7-archive rotation.
