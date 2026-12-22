#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="${1:-/opt/persona-forge}"
DATA_DIR="${BASE_DIR}/data"
BACKUP_DIR="${BASE_DIR}/backups"
KEEP_COUNT="${KEEP_COUNT:-7}"

if [[ ! -d "${DATA_DIR}" ]]; then
  echo "ERROR: Data directory not found: ${DATA_DIR}" >&2
  exit 1
fi

mkdir -p "${BACKUP_DIR}"
chmod 700 "${BACKUP_DIR}"

TS="$(date -u +%Y%m%dT%H%M%SZ)"
STAGE_DIR="$(mktemp -d)"
trap 'rm -rf "${STAGE_DIR}"' EXIT

# 1. Consistent online SQLite backup (safe while persona-forge is live)
if [[ -f "${DATA_DIR}/persona_forge.db" ]]; then
  python3 - "${DATA_DIR}/persona_forge.db" "${STAGE_DIR}/persona_forge.db" <<'PY'
import sqlite3, sys
src_path, dst_path = sys.argv[1], sys.argv[2]
src = sqlite3.connect(src_path)
dst = sqlite3.connect(dst_path)
try:
    src.backup(dst)
finally:
    dst.close()
    src.close()
PY
fi

# 2. Copy encryption keyfile and isolated profiles (exclude browser binary cache in data/home/.cache)
if [[ -f "${DATA_DIR}/master.key" ]]; then
  cp -p "${DATA_DIR}/master.key" "${STAGE_DIR}/master.key"
fi
if [[ -d "${DATA_DIR}/profiles" ]]; then
  cp -a "${DATA_DIR}/profiles" "${STAGE_DIR}/profiles"
fi

ARCHIVE="${BACKUP_DIR}/persona-forge-backup-${TS}.tar.gz"
tar -C "${STAGE_DIR}" -czf "${ARCHIVE}" .
chmod 600 "${ARCHIVE}"

# 3. Retain only latest N backups
ls -1t "${BACKUP_DIR}"/persona-forge-backup-*.tar.gz 2>/dev/null | tail -n +"$((KEEP_COUNT + 1))" | xargs -r rm -f

echo "BACKUP_OK ${ARCHIVE}"
