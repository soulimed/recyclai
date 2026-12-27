#!/usr/bin/env bash
# Restore PostgreSQL from a .sql.gz backup. Does not delete backups.
set -euo pipefail
FILE="${1:?Usage: restore_postgres.sh <backup.sql.gz>}"
: "${POSTGRES_USER:=recyclai}"
: "${POSTGRES_DB:=recyclai}"
: "${POSTGRES_HOST:=localhost}"
: "${POSTGRES_PORT:=5432}"
if [[ -f "$FILE.sha256" ]]; then
  sha256sum -c "$FILE.sha256"
fi
echo "Restoring $FILE into $POSTGRES_DB"
gunzip -c "$FILE" | PGPASSWORD="${POSTGRES_PASSWORD:?Set POSTGRES_PASSWORD}" psql \
  -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB"
echo "OK restore complete"
