#!/usr/bin/env python3
"""Container entrypoint: ensure storage dirs + optional migrations, then exec CMD."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    # Free-hosting default when no DB is wired (Render/Railway without Postgres)
    if not os.environ.get("DATABASE_URL"):
        os.environ["DATABASE_URL"] = "sqlite:////tmp/recyclai.db"

    upload = Path(os.environ.get("UPLOAD_DIR", "/data/uploads"))
    vision = Path(os.environ.get("VISION_ARTIFACT_DIR", "/data/vision/artifacts"))
    upload.mkdir(parents=True, exist_ok=True)
    vision.mkdir(parents=True, exist_ok=True)

    if os.environ.get("RUN_MIGRATIONS", "1") == "1":
        try:
            subprocess.check_call([sys.executable, "-m", "alembic", "upgrade", "head"])
        except subprocess.CalledProcessError as exc:
            print(
                f"WARN: alembic upgrade failed ({exc.returncode}); continuing without migrations",
                file=sys.stderr,
            )
            # SQLite fallback: create tables from models so the API can boot
            try:
                from app.db.base import Base
                from app.db.session import engine
                import app.db.models  # noqa: F401 — register models

                Base.metadata.create_all(bind=engine)
                print("INFO: created schema via SQLAlchemy metadata.create_all", file=sys.stderr)
            except Exception as schema_exc:  # noqa: BLE001
                print(f"WARN: schema bootstrap failed: {schema_exc}", file=sys.stderr)

    if not sys.argv[1:]:
        print("No command provided to entrypoint", file=sys.stderr)
        return 1
    os.execvp(sys.argv[1], sys.argv[1:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
