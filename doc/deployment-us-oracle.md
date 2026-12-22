# Deployment Runbook — `us-oracle` (ARM64 2C/12G)

## 1. Architecture & Isolation
- **Host**: `ubuntu@129.146.113.81` (Ubuntu 20.04.6 LTS, `aarch64`)
- **Directory**: `/opt/persona-forge` (isolated; zero changes to host time/NTP or existing 16 containers)
- **Container**: `persona-forge` (Debian 12 `python:3.13-slim-bookworm` ARM64, `mem_limit: 4g`, `cpus: 1.5`, `shm_size: 1gb`)
- **Network**: Dedicated bridge `persona_forge_net`; published strictly on `127.0.0.1:8787:8787` with mandatory `PERSONA_FORGE_TOKEN` (`/opt/persona-forge/.env`, `chmod 600`).
- **Concurrency Cap**: `PERSONA_FORGE_MAX_CONCURRENT=2` (returns HTTP `429 Too Many Requests` when at capacity).

## 2. Secure Access via SSH Tunnel (No Public Port)
```bash
ssh -N -L 8787:127.0.0.1:8787 ubuntu@129.146.113.81
# Open http://127.0.0.1:8787 locally (API calls require Authorization: Bearer <PERSONA_FORGE_TOKEN>)
```

## 3. Routine Operations
```bash
cd /opt/persona-forge
docker compose -f deploy/docker-compose.yml ps
docker compose -f deploy/docker-compose.yml logs --tail=50
docker compose -f deploy/docker-compose.yml restart
```

## 4. Backup & Restore
```bash
# Online backup (safe while running; retains latest 7 archives with chmod 600)
/opt/persona-forge/deploy/backup.sh /opt/persona-forge

# Non-destructive restore verification
/opt/persona-forge/deploy/restore.sh /opt/persona-forge/backups/<archive>.tar.gz --target-dir /tmp/pf-restore-verify

# Full restore (stop container first)
docker compose -f /opt/persona-forge/deploy/docker-compose.yml stop
/opt/persona-forge/deploy/restore.sh /opt/persona-forge/backups/<archive>.tar.gz --target-dir /opt/persona-forge/data
docker compose -f /opt/persona-forge/deploy/docker-compose.yml start
```

## 5. Rollback
```bash
cd /opt/persona-forge
docker compose -f deploy/docker-compose.yml down
# Existing host services and containers remain completely untouched.
```

## 6. Future Public Domain / Nginx Exposure (Requires Explicit Approval)
Do **not** open public firewall ports or add an nginx vhost without explicit user confirmation. When approved, terminate TLS in nginx with `proxy_pass http://127.0.0.1:8787`, keep `PERSONA_FORGE_TOKEN` enforced, and restrict access by IP/Zero Trust.
