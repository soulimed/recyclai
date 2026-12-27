"""PostgreSQL migration chain compatibility.

Runs only when RECYCLAI_PG_TEST_URL is set (e.g. local Docker Postgres).
SQLite create_all + linear Alembic file chain remain the default CI path.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest


@pytest.mark.skipif(
    not os.environ.get("RECYCLAI_PG_TEST_URL"),
    reason="Set RECYCLAI_PG_TEST_URL to exercise live PostgreSQL migrations",
)
def test_alembic_upgrade_head_on_postgres(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import subprocess
    import sys

    url = os.environ["RECYCLAI_PG_TEST_URL"]
    monkeypatch.setenv("DATABASE_URL", url)
    backend = Path(__file__).resolve().parents[1]
    completed = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(backend),
        capture_output=True,
        text=True,
        env=os.environ.copy(),
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr


def test_phase7b_migration_file_present() -> None:
    versions = Path(__file__).resolve().parents[1] / "alembic" / "versions"
    files = list(versions.glob("*phase7b*.py"))
    assert files, "0011_phase7b migration missing"
    text = files[0].read_text(encoding="utf-8")
    assert "password_hash" in text
    assert "auth_sessions" in text
    assert "project_members" in text
