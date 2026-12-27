#!/usr/bin/env python3
"""Collect Phase 7C performance smoke timings into a baseline report."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
REPORT_DIR = ROOT / "qa-reports" / "performance"


def main() -> int:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    py = BACKEND / ".venv" / "Scripts" / "python.exe"
    if not py.exists():
        py = Path(sys.executable)
    raw_path = REPORT_DIR / "raw-measurements.jsonl"
    if raw_path.exists():
        raw_path.unlink()
    completed = subprocess.run(
        [
            str(py),
            "-m",
            "pytest",
            "tests/qa/test_performance_smoke.py",
            "tests/qa/test_performance_baseline.py",
            "-q",
            "--tb=line",
            "-s",
        ],
        cwd=str(BACKEND),
        capture_output=True,
        text=True,
    )
    out = (completed.stdout or "") + (completed.stderr or "")
    measurements = []
    if raw_path.exists():
        for line in raw_path.read_text(encoding="utf-8").splitlines():
            try:
                measurements.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    if not measurements:
        for line in out.splitlines():
            if line.startswith("PERF "):
                m = re.match(r"PERF\s+(\S+)=([0-9.]+)", line.strip())
                if m:
                    measurements.append({"name": m.group(1), "elapsed_seconds": float(m.group(2))})

    report = {
        "schema_version": "recyclai-performance-baseline-v1",
        "phase": "7c",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "pytest_exit_code": completed.returncode,
        "measurements": measurements,
        "budgets_note": (
            "Soft budgets in tests were set from these smoke measurements with headroom. "
            "Not a load-test certification."
        ),
        "stdout_tail": out[-5000:],
    }
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    json_path = REPORT_DIR / f"performance-baseline-{stamp}.json"
    latest = REPORT_DIR / "performance-baseline-latest.json"
    payload = json.dumps(report, indent=2)
    json_path.write_text(payload, encoding="utf-8")
    latest.write_text(payload, encoding="utf-8")
    md_path = REPORT_DIR / "performance-baseline-latest.md"
    lines = [
        "# Performance Baseline — Phase 7C",
        "",
        f"**Generated:** {report['generated_at']}",
        "",
        "| Operation | Seconds |",
        "|---|---|",
    ]
    for row in measurements:
        lines.append(f"| {row['name']} | {row['elapsed_seconds']:.4f} |")
    if not measurements:
        lines.append("| (no PERF lines captured) | — |")
    lines.extend(["", report["budgets_note"], ""])
    md_path.write_text("\n".join(lines), encoding="utf-8")
    print(md_path.read_text(encoding="utf-8"))
    return 0 if completed.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
