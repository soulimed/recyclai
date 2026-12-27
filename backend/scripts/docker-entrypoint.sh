#!/bin/sh
set -e
mkdir -p "${UPLOAD_DIR:-/data/uploads}" "${VISION_ARTIFACT_DIR:-/data/vision/artifacts}"
if [ "${RUN_MIGRATIONS:-1}" = "1" ]; then
  alembic upgrade head
fi
exec "$@"
