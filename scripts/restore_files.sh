#!/usr/bin/env bash
# Restore application files from tar.gz. Does not delete backups.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FILE="${1:?Usage: restore_files.sh <backup.tar.gz>}"
if [[ -f "$FILE.sha256" ]]; then
  sha256sum -c "$FILE.sha256"
fi
echo "Extracting $FILE into $ROOT"
tar -xzf "$FILE" -C "$ROOT"
echo "OK file restore complete"
