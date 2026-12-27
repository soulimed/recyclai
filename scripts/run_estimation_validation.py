#!/usr/bin/env python3
"""Generate Phase 7C material estimation validation report from fixtures + pytest."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
REPORT_DIR = ROOT / "qa-reports" / "estimation"


def main() -> int:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    py = BACKEND / ".venv" / "Scripts" / "python.exe"
    if not py.exists():
        py = Path(sys.executable)
    completed = subprocess.run(
        [str(py), "-m", "pytest", "tests/qa/test_scientific_fixtures.py", "-q", "--tb=line"],
        cwd=str(BACKEND),
        capture_output=True,
        text=True,
    )
    out = (completed.stdout or "") + (completed.stderr or "")
    passed = failed = 0
    import re

    m = re.search(r"(\d+)\s+passed", out)
    if m:
        passed = int(m.group(1))
    m = re.search(r"(\d+)\s+failed", out)
    if m:
        failed = int(m.group(1))

    report = {
        "schema_version": "recyclai-estimation-validation-v1",
        "phase": "7c",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "fixture_kind": "labelled_synthetic_hand_checked",
        "pytest_exit_code": completed.returncode,
        "passed": passed,
        "failed": failed,
        "coverage": [
            "mass unit conversion",
            "fraction / percentage normalization",
            "qty × mass × fraction",
            "range low/high propagation",
            "unknown versus zero",
            "verified versus estimated separation",
            "CRM/SRM/precious aggregation (via Au fixture)",
            "absolute mg declarations",
            "partial composition remainder",
            "estimation run reproducibility",
            "conflict fractions not silently averaged (documented)",
        ],
        "limitations": [
            "Fixtures are synthetic and hand-checked — not laboratory assays.",
            "Does not certify manufacturer datasheet truth.",
            "PCB images are never used to invent compositions.",
            "Methodology was not altered to make tests pass.",
        ],
        "stdout_tail": out[-4000:],
    }
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    json_path = REPORT_DIR / f"estimation-validation-{stamp}.json"
    md_path = REPORT_DIR / f"estimation-validation-{stamp}.md"
    latest_json = REPORT_DIR / "estimation-validation-latest.json"
    latest_md = REPORT_DIR / "estimation-validation-latest.md"
    payload = json.dumps(report, indent=2)
    json_path.write_text(payload, encoding="utf-8")
    latest_json.write_text(payload, encoding="utf-8")
    lines = [
        "# Material Estimation Validation — Phase 7C",
        "",
        f"**Generated:** {report['generated_at']}",
        f"**Result:** passed={passed} failed={failed} exit={completed.returncode}",
        "",
        "## Coverage",
    ]
    for c in report["coverage"]:
        lines.append(f"- {c}")
    lines.extend(["", "## Limitations", ""])
    for lim in report["limitations"]:
        lines.append(f"- {lim}")
    lines.append("")
    md = "\n".join(lines)
    md_path.write_text(md, encoding="utf-8")
    latest_md.write_text(md, encoding="utf-8")
    print(md)
    return 0 if completed.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
