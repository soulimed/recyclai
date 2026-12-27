#!/usr/bin/env python3
"""Phase 8B dataset preparation report — never fabricates annotations or images."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.modules.vision.dataset import (  # noqa: E402
    dataset_statistics,
    ensure_dataset_layout,
    load_board_metadata,
    load_provenance,
)

VISION = ROOT / "data" / "vision"
OUT = ROOT / "qa-reports" / "phase8b"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    ensure_dataset_layout(VISION)
    stats = dataset_statistics(VISION)
    boards = load_board_metadata(VISION)
    provenance = load_provenance(VISION)

    missing = []
    if stats.get("labelled_sample_count", 0) == 0:
        missing.append("No paired image/label samples under data/vision/{train,val,test}")
    if not boards:
        missing.append("boards.json missing — board-aware leakage checks incomplete")
    if not provenance.get("present"):
        missing.append("PROVENANCE.json missing — copy PROVENANCE.template.json and fill licensing")

    report = {
        "schema_version": "recyclai-phase8b-dataset-v1",
        "phase": "8b",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "overall_status": "ready" if not missing and stats.get("real_world_evaluation_ready") else "incomplete",
        "inventory": {
            "splits": stats.get("splits"),
            "paired_samples": stats.get("labelled_sample_count"),
            "class_distribution": stats.get("class_distribution"),
            "data_class": stats.get("data_class"),
            "duplicate_image_groups": stats.get("duplicate_image_groups"),
            "near_duplicate_groups": stats.get("near_duplicate_groups"),
            "board_split_validation": stats.get("board_split_validation"),
            "annotation_integrity": stats.get("annotation_integrity"),
            "provenance": provenance,
            "boards_mapped": len(set(boards.values())) if boards else 0,
        },
        "missing_prerequisites": missing,
        "procedure": [
            "1. Obtain licensed PCB photographs + YOLO labels (class ids from dataset.yaml).",
            "2. Place files in data/vision/train|val|test/{images,labels} OR flat images/labels then split.",
            "3. Copy boards.json.example → boards.json and map stems to board_id.",
            "4. Copy PROVENANCE.template.json → PROVENANCE.json and fill license/rights.",
            "5. python backend/scripts/vision_dataset_validate.py --root ../data/vision",
            "6. Optionally: python backend/scripts/vision_dataset_validate.py --root ../data/vision --split",
            "7. Never fabricate bounding boxes or commit private corpora without approval.",
        ],
        "synthetic_fixtures_note": "Synthetic evaluation fixtures live in code/qa-reports/vision — not in data/vision.",
    }

    (OUT / "dataset-prepare-latest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    lines = [
        "# Phase 8B Dataset Preparation",
        "",
        f"**Generated:** {report['generated_at']}",
        f"**Overall:** `{report['overall_status']}`",
        f"**Paired samples:** {stats.get('labelled_sample_count', 0)}",
        f"**Data class:** `{stats.get('data_class')}`",
        "",
        "## Missing",
        "",
    ]
    if missing:
        for m in missing:
            lines.append(f"- {m}")
    else:
        lines.append("- none")
    lines.extend(["", "## Procedure", ""])
    for step in report["procedure"]:
        lines.append(f"- {step}")
    lines.append("")
    (OUT / "dataset-prepare-latest.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
