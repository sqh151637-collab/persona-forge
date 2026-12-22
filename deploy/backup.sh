#!/usr/bin/env bash
set -euo pipefail

BASE_DIR="${1:-/opt/persona-forge}"
DATA_DIR="${BASE_DIR}/data"
BACKUP_DIR="${BASE_DIR}/backups"
KEEP_COUNT="${KEEP_COUNT:-7}"
CONTAINER_NAME="${CONTAINER_NAME:-persona-forge}"

if [[ ! -d "${DATA_DIR}" ]]; then
  echo "ERROR: Data directory not found: ${DATA_DIR}" >&2
  exit 1
fi

mkdir -p "${BACKUP_DIR}"
chmod 700 "${BACKUP_DIR}"

TS="$(date -u +%Y%m%dT%H%M%SZ)"
ARCHIVE="${BACKUP_DIR}/persona-forge-backup-${TS}.tar.gz"
umask 077

if [[ -r "${DATA_DIR}/master.key" ]] || [[ ! -e "${DATA_DIR}/master.key" ]]; then
  STAGE_DIR="$(mktemp -d)"
  trap 'rm -rf "${STAGE_DIR}"' EXIT
  if [[ -f "${DATA_DIR}/persona_forge.db" ]]; then
    python3 - "${DATA_DIR}/persona_forge.db" "${STAGE_DIR}/persona_forge.db" <<'PY'
import sqlite3, sys
src = sqlite3.connect(sys.argv[1])
dst = sqlite3.connect(sys.argv[2])
try:
    src.backup(dst)
finally:
    dst.close()
    src.close()
PY
  fi
  [[ -f "${DATA_DIR}/master.key" ]] && cp -p "${DATA_DIR}/master.key" "${STAGE_DIR}/master.key"
  [[ -d "${DATA_DIR}/profiles" ]] && cp -a "${DATA_DIR}/profiles" "${STAGE_DIR}/profiles"
  tar -C "${STAGE_DIR}" -czf "${ARCHIVE}" .
else
  # Container-owned 0600 files: perform online SQLite backup & archive inside running container
  docker exec -i "${CONTAINER_NAME}" python3 - <<'PY' > "${ARCHIVE}"
import io, os, shutil, sqlite3, sys, tarfile, tempfile
from pathlib import Path

data_dir = Path("/data")
with tempfile.TemporaryDirectory() as stage:
    stage_p = Path(stage)
    db_src = data_dir / "persona_forge.db"
    if db_src.exists():
        src = sqlite3.connect(str(db_src))
        dst = sqlite3.connect(str(stage_p / "persona_forge.db"))
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
    key_src = data_dir / "master.key"
    if key_src.exists():
        shutil.copy2(key_src, stage_p / "master.key")
    prof_src = data_dir / "profiles"
    if prof_src.exists():
        shutil.copytree(prof_src, stage_p / "profiles")

    with tarfile.open(fileobj=sys.stdout.buffer, mode="w|gz") as tf:
        for item in sorted(stage_p.iterdir()):
            tf.add(item, arcname=item.name)
PY
fi

chmod 600 "${ARCHIVE}"
ls -1t "${BACKUP_DIR}"/persona-forge-backup-*.tar.gz 2>/dev/null | tail -n +"$((KEEP_COUNT + 1))" | xargs -r rm -f

echo "BACKUP_OK ${ARCHIVE}"
