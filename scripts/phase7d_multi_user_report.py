#!/usr/bin/env python3
"""Run multi-user pytest suite and write Phase 7D multi-user report."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
OUT = ROOT / "qa-reports" / "phase7d"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    py = BACKEND / ".venv" / "Scripts" / "python.exe"
    if not py.exists():
        py = Path(sys.executable)
    completed = subprocess.run(
        [str(py), "-m", "pytest", "tests/qa/test_multi_user_validation.py", "-q", "--tb=line"],
        cwd=str(BACKEND),
        capture_output=True,
        text=True,
    )
    out = (completed.stdout or "") + (completed.stderr or "")
    passed = failed = 0
    m = re.search(r"(\d+)\s+passed", out)
    if m:
        passed = int(m.group(1))
    m = re.search(r"(\d+)\s+failed", out)
    if m:
        failed = int(m.group(1))
    raw = {}
    raw_path = OUT / "multi-user-raw.json"
    if raw_path.exists():
        raw = json.loads(raw_path.read_text(encoding="utf-8"))

    report = {
        "schema_version": "recyclai-multi-user-v1",
        "phase": "7d",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "overall_status": "passed" if completed.returncode == 0 else "failed",
        "pytest_passed": passed,
        "pytest_failed": failed,
        "measurements": raw,
        "limitations": [
            "SQLite sequential smoke — not a claim of production concurrent scalability.",
            "Postgres under Docker concurrency remains blocked until Compose is available.",
        ],
        "stdout_tail": out[-3000:],
    }
    latest = OUT / "multi-user-latest.json"
    md = OUT / "multi-user-latest.md"
    latest.write_text(json.dumps(report, indent=2), encoding="utf-8")
    lines = [
        "# Multi-User Validation — Phase 7D",
        "",
        f"**Generated:** {report['generated_at']}",
        f"**Overall:** `{report['overall_status']}`",
        f"- pytest passed={passed} failed={failed}",
        f"- measurements={json.dumps(raw)}",
        "",
        "## Limitations",
    ]
    for lim in report["limitations"]:
        lines.append(f"- {lim}")
    lines.append("")
    md.write_text("\n".join(lines), encoding="utf-8")
    print(md.read_text(encoding="utf-8"))
    return 0 if completed.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
