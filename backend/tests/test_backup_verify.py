"""Backup integrity helper smoke test (no live Postgres required)."""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path


def test_verify_backup_script(tmp_path: Path) -> None:
    payload = tmp_path / "demo.bak"
    payload.write_bytes(b"recyclai-backup-fixture")
    digest = hashlib.sha256(payload.read_bytes()).hexdigest()
    (tmp_path / "demo.bak.sha256").write_text(f"{digest}  demo.bak\n", encoding="utf-8")
    script = Path(__file__).resolve().parents[2] / "scripts" / "verify_backup.py"
    completed = subprocess.run(
        [sys.executable, str(script), str(payload)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "OK" in completed.stdout
