#!/usr/bin/env python3
"""Phase 8B vision model evaluation gate + optional real inference.

- Never silently downloads weights.
- Never invents labels or accuracy.
- If labelled test set + local weights exist, runs metrics; else reports blocked.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.modules.vision.dataset import dataset_statistics  # noqa: E402
from app.modules.vision.evaluation.metrics import (  # noqa: E402
    confidence_calibration,
    evaluate_detections,
)
from app.modules.vision.schemas import PCB_CLASSES  # noqa: E402

VISION = ROOT / "data" / "vision"
OUT = ROOT / "qa-reports" / "phase8b"


def _weights_path() -> Path | None:
    raw = (os.environ.get("VISION_YOLO_WEIGHTS") or "").strip()
    if not raw:
        return None
    path = Path(raw)
    return path if path.is_file() else None


def _class_name(cls_id: int) -> str:
    if 0 <= cls_id < len(PCB_CLASSES):
        return PCB_CLASSES[cls_id]
    return str(cls_id)


def _load_yolo_labels(label_path: Path) -> list[dict]:
    dets: list[dict] = []
    for line in label_path.read_text(encoding="utf-8").splitlines():
        parts = line.strip().split()
        if len(parts) != 5:
            continue
        cls_id, xc, yc, w, h = (float(x) for x in parts)
        x1 = xc - w / 2
        y1 = yc - h / 2
        x2 = xc + w / 2
        y2 = yc + h / 2
        dets.append(
            {
                "class": _class_name(int(cls_id)),
                "box": [x1, y1, x2, y2],
                "confidence": 1.0,
            }
        )
    return dets


def _try_predict(weights: Path, image_path: Path) -> list[dict] | None:
    try:
        from ultralytics import YOLO
    except ImportError:
        return None
    model = YOLO(str(weights))
    results = model.predict(source=str(image_path), verbose=False)
    preds: list[dict] = []
    if not results:
        return preds
    boxes = getattr(results[0], "boxes", None)
    if boxes is None:
        return preds
    xyxyn = getattr(boxes, "xyxyn", None)
    cls = getattr(boxes, "cls", None)
    conf = getattr(boxes, "conf", None)
    if xyxyn is None:
        return preds
    for i in range(len(xyxyn)):
        x1, y1, x2, y2 = (float(v) for v in xyxyn[i].tolist())
        cls_id = int(cls[i].item()) if cls is not None else 0
        preds.append(
            {
                "class": _class_name(cls_id),
                "box": [x1, y1, x2, y2],
                "confidence": float(conf[i].item()) if conf is not None else 0.0,
            }
        )
    return preds


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    stats = dataset_statistics(VISION) if VISION.exists() else {"labelled_sample_count": 0, "splits": {}}
    weights = _weights_path()
    test_dir = VISION / "test" / "images"
    test_images = (
        [p for p in test_dir.glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}]
        if test_dir.exists()
        else []
    )

    missing: list[str] = []
    if int(stats.get("labelled_sample_count") or 0) == 0:
        missing.append("No labelled PCB samples in data/vision")
    if not test_images:
        missing.append("No images in data/vision/test/images")
    if weights is None:
        missing.append("VISION_YOLO_WEIGHTS not set to an existing local .pt file (no silent download)")

    metrics_block: dict | None = None
    calibration: dict | None = None
    mode = "blocked"

    if not missing:
        all_gt: list[dict] = []
        all_pred: list[dict] = []
        ultralytics_missing = False
        for img in test_images:
            lbl = VISION / "test" / "labels" / f"{img.stem}.txt"
            if not lbl.exists():
                continue
            all_gt.extend(_load_yolo_labels(lbl))
            preds = _try_predict(weights, img)
            if preds is None:
                ultralytics_missing = True
                break
            all_pred.extend(preds)
        if ultralytics_missing:
            missing.append("ultralytics not installed — cannot run inference on local weights")
            mode = "blocked"
        else:
            metrics_block = evaluate_detections(
                all_pred,
                all_gt,
                model_version=str(weights.name),
                dataset_version=str(stats.get("dataset_version") or "vision-dataset-v0"),
            )
            calibration = confidence_calibration(all_pred, all_gt)
            mode = "evaluated_real_test_set"

    synthetic_path = ROOT / "qa-reports" / "vision" / "vision-eval-latest.json"
    synthetic = synthetic_path.exists()

    report = {
        "schema_version": "recyclai-phase8b-vision-eval-v1",
        "phase": "8b",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "overall_status": mode,
        "weights_path_configured": weights is not None,
        "weights_path": str(weights) if weights else None,
        "missing_prerequisites": missing,
        "dataset_stats_summary": {
            "paired_samples": stats.get("labelled_sample_count"),
            "splits": stats.get("splits"),
            "real_world_evaluation_ready": stats.get("real_world_evaluation_ready"),
            "data_class": stats.get("data_class"),
        },
        "real_test_metrics": metrics_block,
        "confidence_calibration": calibration,
        "fp_fn_analysis": (
            {
                "false_positives": (metrics_block or {}).get("fp"),
                "false_negatives": (metrics_block or {}).get("fn"),
                "true_positives": (metrics_block or {}).get("tp"),
                "per_class": (metrics_block or {}).get("per_class"),
                "confusion_matrix": (metrics_block or {}).get("confusion_matrix"),
            }
            if metrics_block
            else None
        ),
        "synthetic_baseline_ref": "qa-reports/vision/vision-eval-latest.json" if synthetic else None,
        "synthetic_baseline_note": (
            "Synthetic fixture metrics are NOT real-world PCB accuracy."
        ),
        "model_format": {
            "expected": "Ultralytics YOLO .pt compatible with dataset.yaml class ids",
            "env": "VISION_YOLO_WEIGHTS=/absolute/path/to/best.pt",
            "train": "python backend/scripts/vision_train.py --data ../data/vision/dataset.yaml --model <local_or_arch>",
            "no_silent_download": True,
        },
        "ocr_matching_note": (
            "OCR and component-matching metrics remain available via Phase 7C synthetic pipeline "
            "and Visual BOM review; they are not claimed as field accuracy without labelled corpora."
        ),
    }
    (OUT / "vision-evaluation-latest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    lines = [
        "# Phase 8B Vision Model Evaluation",
        "",
        f"**Generated:** {report['generated_at']}",
        f"**Overall:** `{mode}`",
        "",
        "## Missing prerequisites",
        "",
    ]
    if missing:
        for m in missing:
            lines.append(f"- {m}")
    else:
        lines.append("- none")
    lines.extend(["", "## Real test metrics", ""])
    if metrics_block:
        lines.append(f"- precision={metrics_block.get('precision')}")
        lines.append(f"- recall={metrics_block.get('recall')}")
        lines.append(f"- f1={metrics_block.get('f1')}")
        lines.append(f"- mAP50={metrics_block.get('mAP50')}")
        lines.append(f"- mAP50_95={metrics_block.get('mAP50_95')}")
        lines.append(f"- tp/fp/fn={metrics_block.get('tp')}/{metrics_block.get('fp')}/{metrics_block.get('fn')}")
    else:
        lines.append("- not computed (blocked)")
    lines.extend(
        [
            "",
            "## Separation",
            "",
            "- Synthetic fixtures ≠ genuine labelled PCB evaluation.",
            "- Accuracy claims require labelled test set + local weights + provenance.",
            "",
        ]
    )
    (OUT / "vision-evaluation-latest.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
