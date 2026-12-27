#!/usr/bin/env python3
"""Container entrypoint: ensure storage dirs + optional migrations, then exec CMD."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    upload = Path(os.environ.get("UPLOAD_DIR", "/data/uploads"))
    vision = Path(os.environ.get("VISION_ARTIFACT_DIR", "/data/vision/artifacts"))
    upload.mkdir(parents=True, exist_ok=True)
    vision.mkdir(parents=True, exist_ok=True)
    if os.environ.get("RUN_MIGRATIONS", "1") == "1":
        subprocess.check_call([sys.executable, "-m", "alembic", "upgrade", "head"])
    if not sys.argv[1:]:
        print("No command provided to entrypoint", file=sys.stderr)
        return 1
    os.execvp(sys.argv[1], sys.argv[1:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
