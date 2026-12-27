#!/usr/bin/env python3
"""Repair board leakage + exact duplicates in data/vision (no fabricated labels)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.modules.vision.dataset.board_split_repair import (  # noqa: E402
    remove_exact_duplicate_images,
    repair_board_splits,
)
from app.modules.vision.dataset.quality_gates import evaluate_quality_gates  # noqa: E402

DEST = ROOT / "data" / "vision"


def main() -> int:
    repair = repair_board_splits(DEST)
    dedupe = remove_exact_duplicate_images(DEST)
    report = evaluate_quality_gates(DEST)
    out = {
        "repair": repair,
        "dedupe": dedupe,
        "quality_overall": report["overall_status"],
        "failed": report.get("failed"),
    }
    qa = ROOT / "qa-reports" / "phase8c"
    qa.mkdir(parents=True, exist_ok=True)
    (qa / "board-split-repair-latest.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    (qa / "dataset-quality-latest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0 if report["overall_status"] == "passed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
