#!/usr/bin/env python3
"""Evaluate a local PCB YOLO checkpoint on data/vision/test (held-out). No downloads."""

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
OUT = ROOT / "qa-reports" / "phase8c"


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
        x1, y1 = xc - w / 2, yc - h / 2
        x2, y2 = xc + w / 2, yc + h / 2
        dets.append({"class": _class_name(int(cls_id)), "box": [x1, y1, x2, y2], "confidence": 1.0})
    return dets


def _predict(weights: Path, image_path: Path) -> list[dict]:
    os.environ.setdefault("YOLO_OFFLINE", "1")
    from ultralytics import YOLO

    model = YOLO(str(weights))
    results = model.predict(source=str(image_path), verbose=False, device="cpu")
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
    weights = Path(sys.argv[1]) if len(sys.argv) > 1 else VISION / "weights" / "active.pt"
    if not weights.is_file():
        print(f"Weights not found: {weights}")
        return 1

    test_dir = VISION / "test" / "images"
    images = [p for p in test_dir.glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}]
    if not images:
        print("No test images")
        return 1

    all_preds: list[dict] = []
    all_gts: list[dict] = []
    for img in sorted(images):
        lbl = VISION / "test" / "labels" / f"{img.stem}.txt"
        if not lbl.exists():
            continue
        preds = _predict(weights, img)
        gts = _load_yolo_labels(lbl)
        for p in preds:
            p["image_id"] = img.name
        for g in gts:
            g["image_id"] = img.name
        all_preds.extend(preds)
        all_gts.extend(gts)

    metrics = evaluate_detections(all_preds, all_gts, iou_threshold=0.5)
    # Prefer Ultralytics native val for mAP when possible
    ultra_map: dict | None = None
    try:
        from ultralytics import YOLO

        model = YOLO(str(weights))
        import yaml

        cfg = yaml.safe_load((VISION / "dataset.yaml").read_text(encoding="utf-8")) or {}
        cfg["path"] = str(VISION.resolve())
        train_yaml = VISION / "dataset.train.yaml"
        train_yaml.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
        val = model.val(
            data=str(train_yaml),
            split="test",
            imgsz=256,
            device="cpu",
            plots=True,
            project=str(ROOT / "runs" / "vision"),
            name="pcb_baseline_8c_test_eval",
            exist_ok=True,
        )
        box = getattr(val, "box", None)
        if box is not None:
            ultra_map = {
                "map50": float(getattr(box, "map50", float("nan"))),
                "map50_95": float(getattr(box, "map", float("nan"))),
                "precision": float(getattr(box, "mp", float("nan"))),
                "recall": float(getattr(box, "mr", float("nan"))),
            }
    except Exception as exc:  # noqa: BLE001
        ultra_map = {"error": str(exc)}

    report = {
        "schema_version": "recyclai-phase8c-eval-v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "weights": str(weights.resolve()),
        "test_images": len(images),
        "pred_boxes": len(all_preds),
        "gt_boxes": len(all_gts),
        "dataset_stats": {
            "labelled_sample_count": dataset_statistics(VISION).get("labelled_sample_count"),
            "splits": dataset_statistics(VISION).get("splits"),
        },
        "box_metrics_iou50": metrics,
        "ultralytics_test_split": ultra_map,
        "calibration": confidence_calibration(all_preds, all_gts) if all_preds else None,
        "limitations": [
            "Baseline model; metrics are not general PCB detection accuracy",
            "Test set must not be used for training/tuning",
            "Low imgsz / limited epochs / CPU — expect weak absolute numbers",
        ],
    }
    (OUT / "baseline-eval-latest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    lines = [
        "# Phase 8C Baseline Evaluation (held-out test)",
        "",
        f"**Generated:** {report['generated_at']}",
        f"**Weights:** `{weights}`",
        f"**Test images:** {len(images)}",
        "",
        "## Ultralytics test split (when available)",
        "",
        f"```json\n{json.dumps(ultra_map, indent=2)}\n```",
        "",
        "## Box metrics @ IoU 0.5 (internal)",
        "",
        f"```json\n{json.dumps(metrics, indent=2)}\n```",
        "",
        "## Limitations",
        "",
    ]
    for lim in report["limitations"]:
        lines.append(f"- {lim}")
    (OUT / "baseline-eval-latest.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
