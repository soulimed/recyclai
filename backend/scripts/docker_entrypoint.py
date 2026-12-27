#!/usr/bin/env python3
"""Container entrypoint: ensure storage dirs + optional migrations, then exec CMD."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

# Ensure /app is importable (Render/Docker WORKDIR)
_APP_ROOT = Path(__file__).resolve().parents[1]
if str(_APP_ROOT) not in sys.path:
    sys.path.insert(0, str(_APP_ROOT))
os.chdir(_APP_ROOT)


def _is_sqlite(url: str) -> bool:
    return url.startswith("sqlite:")


def _bootstrap_schema() -> None:
    from app.db.base import Base
    from app.db.session import engine
    import app.db.models  # noqa: F401 — register models

    Base.metadata.create_all(bind=engine)
    print("INFO: created schema via SQLAlchemy metadata.create_all", file=sys.stderr)


def main() -> int:
    # Free-hosting default when no DB is wired (Render without Postgres)
    if not os.environ.get("DATABASE_URL"):
        os.environ["DATABASE_URL"] = "sqlite:////tmp/recyclai.db"

    db_url = os.environ["DATABASE_URL"]

    upload = Path(os.environ.get("UPLOAD_DIR", "/data/uploads"))
    vision = Path(os.environ.get("VISION_ARTIFACT_DIR", "/data/vision/artifacts"))
    upload.mkdir(parents=True, exist_ok=True)
    vision.mkdir(parents=True, exist_ok=True)

    run_migrations = os.environ.get("RUN_MIGRATIONS", "1") == "1"
    if run_migrations and _is_sqlite(db_url):
        # Alembic revisions use Postgres-only types (UUID, now()); use ORM create_all on SQLite.
        print("INFO: SQLite detected — skipping alembic, using create_all", file=sys.stderr)
        try:
            _bootstrap_schema()
        except Exception as schema_exc:  # noqa: BLE001
            print(f"WARN: schema bootstrap failed: {schema_exc}", file=sys.stderr)
    elif run_migrations:
        try:
            subprocess.check_call([sys.executable, "-m", "alembic", "upgrade", "head"])
        except subprocess.CalledProcessError as exc:
            print(
                f"WARN: alembic upgrade failed ({exc.returncode}); trying create_all",
                file=sys.stderr,
            )
            try:
                _bootstrap_schema()
            except Exception as schema_exc:  # noqa: BLE001
                print(f"WARN: schema bootstrap failed: {schema_exc}", file=sys.stderr)

    if not sys.argv[1:]:
        print("No command provided to entrypoint", file=sys.stderr)
        return 1
    os.execvp(sys.argv[1], sys.argv[1:])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
