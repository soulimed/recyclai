#!/usr/bin/env python3
"""Phase 8C dataset quality gates — report BLOCKED when requirements unmet."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.modules.vision.dataset.quality_gates import evaluate_quality_gates  # noqa: E402

VISION = ROOT / "data" / "vision"
OUT = ROOT / "qa-reports" / "phase8c"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    report = evaluate_quality_gates(VISION)
    report["phase"] = "8c"
    report["generated_at"] = datetime.now(timezone.utc).isoformat()
    (OUT / "dataset-quality-latest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    lines = [
        "# Phase 8C Dataset Quality Gates",
        "",
        f"**Generated:** {report['generated_at']}",
        f"**Overall:** `{report['overall_status']}`",
        "",
        "## Statistics",
        "",
    ]
    for k, v in (report.get("statistics") or {}).items():
        lines.append(f"- **{k}**: `{v}`")
    lines.extend(["", "## Checks", ""])
    for c in report.get("checks") or []:
        mark = "PASS" if c.get("ok") else "FAIL"
        lines.append(f"- [{mark}] `{c['name']}` — {c.get('detail')}")
    if report.get("failed"):
        lines.extend(["", "## BLOCKED — missing", ""])
        for name in report["failed"]:
            lines.append(f"- {name}")
        lines.append("")
        lines.append(report.get("note") or "")
    lines.append("")
    (OUT / "dataset-quality-latest.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 0 if report["overall_status"] == "passed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
