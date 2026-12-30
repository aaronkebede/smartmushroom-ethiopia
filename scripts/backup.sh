#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKUP_DIR="${BACKUP_DIR:-$ROOT_DIR/backups}"
mkdir -p "$BACKUP_DIR"
TS="$(date -u +%Y%m%d_%H%M%S)"

if [ -n "${DATABASE_URL:-}" ] && [[ "$DATABASE_URL" == postgres* ]]; then
  OUT="$BACKUP_DIR/smartmushroom_pg_${TS}.sql.gz"
  pg_dump "$DATABASE_URL" | gzip > "$OUT"
  echo "PostgreSQL backup saved: $OUT"
else
  DB_FILE="$ROOT_DIR/backend/data/smartmushroom.db"
  OUT="$BACKUP_DIR/smartmushroom_sqlite_${TS}.db"
  if command -v sqlite3 >/dev/null 2>&1; then
    sqlite3 "$DB_FILE" ".backup '$OUT'"
  else
    cp "$DB_FILE" "$OUT"
  fi
  echo "SQLite backup saved: $OUT"
fi

