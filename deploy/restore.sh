#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <backup.tar.gz> [--target-dir <dir>]" >&2
  exit 2
fi

ARCHIVE="$1"
shift
TARGET_DIR="/opt/persona-forge/data"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target-dir)
      TARGET_DIR="$2"
      shift 2
      ;;
    *)
      echo "Unknown argument: $1" >&2
      exit 2
      ;;
  esac
done

if [[ ! -f "${ARCHIVE}" ]]; then
  echo "ERROR: Backup archive not found: ${ARCHIVE}" >&2
  exit 1
fi

mkdir -p "${TARGET_DIR}"
tar -C "${TARGET_DIR}" -xzf "${ARCHIVE}"

if [[ -f "${TARGET_DIR}/master.key" ]]; then
  chmod 600 "${TARGET_DIR}/master.key"
fi

if [[ -f "${TARGET_DIR}/persona_forge.db" ]]; then
  python3 - "${TARGET_DIR}/persona_forge.db" <<'PY'
import sqlite3, sys
conn = sqlite3.connect(sys.argv[1])
try:
    res = conn.execute("PRAGMA integrity_check;").fetchone()[0]
    if res != "ok":
        raise SystemExit(f"SQLite integrity check failed: {res}")
    count = conn.execute("SELECT COUNT(*) FROM profiles;").fetchone()[0]
    print(f"SQLITE_OK integrity={res} profiles={count}")
finally:
    conn.close()
PY
fi

echo "RESTORE_OK ${TARGET_DIR}"
