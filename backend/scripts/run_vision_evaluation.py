#!/usr/bin/env python3
"""Run Phase 7C vision evaluation and write JSON/Markdown reports.

Uses labelled synthetic fixtures when no real weights/test set are present.
Never invents detections or claims production accuracy.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings
from app.modules.vision.dataset import DATASET_VERSION, dataset_statistics, ensure_dataset_layout
from app.modules.vision.evaluation import (
    confidence_calibration,
    evaluate_component_matching,
    evaluate_detections,
    evaluate_ocr,
)

# Explicitly labelled SYNTHETIC fixtures for deterministic CI (not real PCB photos)
SYNTHETIC_GT = [
    {"class": "resistor", "box": [10.0, 10.0, 50.0, 30.0]},
    {"class": "capacitor", "box": [60.0, 10.0, 100.0, 40.0]},
    {"class": "integrated_circuit", "box": [20.0, 50.0, 80.0, 110.0]},
]
SYNTHETIC_PRED_GOOD = [
    {"class": "resistor", "box": [11.0, 11.0, 49.0, 29.0], "confidence": 0.92},
    {"class": "capacitor", "box": [62.0, 12.0, 98.0, 38.0], "confidence": 0.88},
    {"class": "integrated_circuit", "box": [22.0, 52.0, 78.0, 108.0], "confidence": 0.81},
    {"class": "diode", "box": [200.0, 200.0, 220.0, 220.0], "confidence": 0.55},  # FP
]
OCR_PRED = ["LM7805", "STM32F103", "10K"]
OCR_GT = ["LM7805", "STM32F103", "10k"]
MATCH_GT = [
    {"expected_part": "LM7805CT", "predicted_part": "LM7805CT", "synthetic": True},
    {"expected_part": "STM32F103C8T6", "predicted_part": "STM32F103C8T6", "synthetic": True},
    {"expected_part": "RC0603FR", "predicted_part": "WRONG", "synthetic": True},
]


def main() -> int:
    settings = get_settings()
    vision_root = Path(settings.vision_dataset_dir)
    if not vision_root.is_absolute():
        vision_root = (ROOT / vision_root).resolve() if (ROOT / vision_root).exists() else (Path.cwd() / vision_root)
    # Prefer repo data/vision
    candidate = ROOT / "data" / "vision"
    if candidate.exists():
        vision_root = candidate

    ensure_dataset_layout(vision_root)
    stats = dataset_statistics(vision_root)
    weights = (settings.vision_yolo_weights or "").strip()
    weights_available = bool(weights) and Path(weights).is_file()

    detection = evaluate_detections(
        SYNTHETIC_PRED_GOOD,
        SYNTHETIC_GT,
        model_version="synthetic-fixture-evaluator",
        dataset_version=DATASET_VERSION,
    )
    detection["fixture_kind"] = "labelled_synthetic"
    detection["weights_available"] = weights_available
    detection["demo_mode_separate"] = not weights_available
    if not weights_available:
        detection["unavailable"] = (
            "Real YOLO weights not configured — synthetic labelled fixture metrics only; "
            "not a claim of PCB model accuracy."
        )

    ocr = evaluate_ocr(OCR_PRED, OCR_GT, dataset_version=DATASET_VERSION)
    matching = evaluate_component_matching([], MATCH_GT)
    calibration = confidence_calibration(SYNTHETIC_PRED_GOOD, SYNTHETIC_GT)

    report = {
        "schema_version": "recyclai-vision-eval-v1",
        "phase": "7c",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset": stats,
        "detection": detection,
        "ocr": ocr,
        "component_matching": matching,
        "calibration": calibration,
        "limitations": [
            "Synthetic fixtures are labelled explicitly — not real PCB photographs.",
            "Without VISION_YOLO_WEIGHTS, real inference accuracy is not evaluated.",
            "Detection, OCR, identification, and material verification remain separate stages.",
            "mAP/F1 on fixtures do not certify field performance.",
        ],
    }

    out_dir = ROOT / "qa-reports" / "vision"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    json_path = out_dir / f"vision-eval-{stamp}.json"
    md_path = out_dir / f"vision-eval-{stamp}.md"
    latest_json = out_dir / "vision-eval-latest.json"
    latest_md = out_dir / "vision-eval-latest.md"

    payload = json.dumps(report, indent=2)
    json_path.write_text(payload, encoding="utf-8")
    latest_json.write_text(payload, encoding="utf-8")

    lines = [
        "# Vision Evaluation Report — Phase 7C",
        "",
        f"**Generated:** {report['generated_at']}",
        f"**Dataset version:** `{DATASET_VERSION}`",
        f"**Weights available:** `{weights_available}`",
        f"**Paired labelled samples in dataset tree:** {stats.get('paired_samples', 0)}",
        "",
        "## Detection (labelled synthetic fixture)",
        f"- precision={detection.get('precision')}",
        f"- recall={detection.get('recall')}",
        f"- f1={detection.get('f1')}",
        f"- mAP50={detection.get('mAP50')}",
        f"- mAP50_95={detection.get('mAP50_95')}",
        f"- tp/fp/fn={detection.get('tp')}/{detection.get('fp')}/{detection.get('fn')}",
        "",
        "## OCR",
        f"- CER={ocr.get('character_error_rate')}",
        f"- WER={ocr.get('word_error_rate')}",
        f"- exact={ocr.get('exact_marking_match_rate')}",
        "",
        "## Component matching",
        f"- top1_accuracy={matching.get('top1_accuracy')}",
        "",
        "## Limitations",
    ]
    for item in report["limitations"]:
        lines.append(f"- {item}")
    lines.append("")
    md = "\n".join(lines)
    md_path.write_text(md, encoding="utf-8")
    latest_md.write_text(md, encoding="utf-8")
    print(md)
    print(f"Wrote {json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
