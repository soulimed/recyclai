#!/usr/bin/env bash
# PostgreSQL logical backup. Does not delete prior backups.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_DIR="${BACKUP_DIR:-$ROOT/backups/postgres}"
mkdir -p "$OUT_DIR"
FILE="$OUT_DIR/recyclai-$STAMP.sql.gz"
: "${POSTGRES_USER:=recyclai}"
: "${POSTGRES_DB:=recyclai}"
: "${POSTGRES_HOST:=localhost}"
: "${POSTGRES_PORT:=5432}"
echo "Writing $FILE"
PGPASSWORD="${POSTGRES_PASSWORD:?Set POSTGRES_PASSWORD}" pg_dump \
  -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  --no-owner --format=plain | gzip > "$FILE"
sha256sum "$FILE" > "$FILE.sha256"
echo "OK $FILE"
