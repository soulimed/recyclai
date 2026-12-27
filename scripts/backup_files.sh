#!/usr/bin/env bash
# Application file backup (uploads, reports, vision artifacts). Never deletes backups.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_DIR="${BACKUP_DIR:-$ROOT/backups/files}"
mkdir -p "$OUT_DIR"
FILE="$OUT_DIR/recyclai-files-$STAMP.tar.gz"
UPLOAD_DIR="${UPLOAD_DIR:-$ROOT/data/uploads}"
VISION_DIR="${VISION_ARTIFACT_DIR:-$ROOT/data/vision}"
echo "Writing $FILE"
tar -czf "$FILE" -C "$(dirname "$UPLOAD_DIR")" "$(basename "$UPLOAD_DIR")" \
  -C "$(dirname "$VISION_DIR")" "$(basename "$VISION_DIR")" 2>/dev/null || \
  tar -czf "$FILE" -C "$ROOT" data/uploads data/vision
sha256sum "$FILE" > "$FILE.sha256"
echo "OK $FILE"
