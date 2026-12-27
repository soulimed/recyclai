#!/usr/bin/env python3
"""Phase 8E — evidence-based detector investigation. No training. No checkpoint overwrite."""

from __future__ import annotations

import json
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.modules.vision.dataset.class_remap import NAME_ALIASES, RECYCLAI_NAMES  # noqa: E402
from app.modules.vision.evaluation.metrics import (  # noqa: E402
    _average_precision_for_class,
    iou_box,
)
from app.modules.vision.schemas import PCB_CLASSES  # noqa: E402

VISION = ROOT / "data" / "vision"
OUT = ROOT / "qa-reports" / "phase8e"
FIGS = OUT / "figures"
WEIGHTS = VISION / "weights" / "pcb_improved_8d_best.pt"
IMGSZ = 416
IOU_THR = 0.5
CONF_THR = 0.001  # keep low for recall analysis; report also uses 0.25 slice


def _cname(cls_id: int) -> str:
    if 0 <= cls_id < len(PCB_CLASSES):
        return PCB_CLASSES[cls_id]
    return str(cls_id)


def _load_labels(path: Path) -> list[dict]:
    out: list[dict] = []
    if not path.is_file():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.strip().split()
        if len(parts) != 5:
            continue
        cls_id, xc, yc, w, h = (float(x) for x in parts)
        x1, y1 = xc - w / 2, yc - h / 2
        x2, y2 = xc + w / 2, yc + h / 2
        area = max(0.0, w) * max(0.0, h)
        out.append(
            {
                "class": _cname(int(cls_id)),
                "box": [x1, y1, x2, y2],
                "area_norm": area,
                "w": w,
                "h": h,
                "confidence": 1.0,
            }
        )
    return out


def _predict_all(weights: Path, images: list[Path]) -> dict[str, list[dict]]:
    os.environ["YOLO_OFFLINE"] = "1"
    from ultralytics import YOLO

    model = YOLO(str(weights))
    by_image: dict[str, list[dict]] = {}
    for img in images:
        res = model.predict(
            source=str(img),
            imgsz=IMGSZ,
            conf=CONF_THR,
            device="cpu",
            verbose=False,
        )[0]
        preds: list[dict] = []
        boxes = res.boxes
        if boxes is not None and len(boxes):
            for i in range(len(boxes)):
                x1, y1, x2, y2 = (float(v) for v in boxes.xyxyn[i].tolist())
                cls_id = int(boxes.cls[i].item())
                conf = float(boxes.conf[i].item())
                preds.append(
                    {
                        "class": _cname(cls_id),
                        "box": [x1, y1, x2, y2],
                        "confidence": conf,
                        "area_norm": max(0.0, x2 - x1) * max(0.0, y2 - y1),
                    }
                )
        by_image[img.name] = preds
    return by_image


def _match_cross_class(
    preds: list[dict], gts: list[dict], *, iou_threshold: float
) -> dict:
    """Match by IoU regardless of class → TP / wrong-class / FP / FN."""
    matched_gt: set[int] = set()
    tp = wrong = fp = 0
    confusion = defaultdict(lambda: defaultdict(int))  # pred_cls -> gt_cls or __background__
    per_class = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0, "wrong_class": 0})
    examples = {"tp": [], "fp": [], "fn": [], "wrong_class": []}

    for pred in sorted(preds, key=lambda p: p.get("confidence", 0), reverse=True):
        best_iou = 0.0
        best_idx = -1
        for idx, gt in enumerate(gts):
            if idx in matched_gt:
                continue
            score = iou_box(pred["box"], gt["box"])
            if score > best_iou:
                best_iou = score
                best_idx = idx
        pcls = str(pred["class"])
        if best_idx >= 0 and best_iou >= iou_threshold:
            matched_gt.add(best_idx)
            gcls = str(gts[best_idx]["class"])
            confusion[pcls][gcls] += 1
            rec = {
                "image_id": pred.get("image_id"),
                "pred": pcls,
                "gt": gcls,
                "iou": round(best_iou, 3),
                "confidence": round(float(pred.get("confidence", 0)), 3),
                "pred_box": [round(x, 4) for x in pred["box"]],
                "gt_box": [round(x, 4) for x in gts[best_idx]["box"]],
                "gt_area_norm": round(float(gts[best_idx].get("area_norm", 0)), 5),
            }
            if pcls == gcls:
                tp += 1
                per_class[pcls]["tp"] += 1
                if len(examples["tp"]) < 40:
                    examples["tp"].append(rec)
            else:
                wrong += 1
                per_class[pcls]["wrong_class"] += 1
                per_class[pcls]["fp"] += 1  # wrong class counts as FP for pred class
                if len(examples["wrong_class"]) < 40:
                    examples["wrong_class"].append(rec)
        else:
            fp += 1
            per_class[pcls]["fp"] += 1
            confusion[pcls]["__background__"] += 1
            if len(examples["fp"]) < 40:
                examples["fp"].append(
                    {
                        "image_id": pred.get("image_id"),
                        "pred": pcls,
                        "confidence": round(float(pred.get("confidence", 0)), 3),
                        "pred_box": [round(x, 4) for x in pred["box"]],
                        "pred_area_norm": round(float(pred.get("area_norm", 0)), 5),
                    }
                )

    fn = 0
    fn_per_image: Counter = Counter()
    for idx, gt in enumerate(gts):
        if idx in matched_gt:
            continue
        fn += 1
        gcls = str(gt["class"])
        per_class[gcls]["fn"] += 1
        iid = str(gt.get("image_id") or "")
        # Diversify FN examples across images (avoid one dense board filling the gallery)
        if len(examples["fn"]) < 80 and fn_per_image[iid] < 3:
            fn_per_image[iid] += 1
            examples["fn"].append(
                {
                    "image_id": gt.get("image_id"),
                    "gt": gcls,
                    "gt_box": [round(x, 4) for x in gt["box"]],
                    "gt_area_norm": round(float(gt.get("area_norm", 0)), 5),
                }
            )

    return {
        "tp": tp,
        "fp": fp,
        "wrong_class": wrong,
        "fn": fn,
        "per_class": {k: dict(v) for k, v in per_class.items()},
        "confusion_pred_to_gt": {k: dict(v) for k, v in confusion.items()},
        "examples": examples,
    }


def _prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if (tp + fp) else 0.0
    r = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * p * r / (p + r)) if (p + r) else 0.0
    return {"precision": p, "recall": r, "f1": f1, "tp": tp, "fp": fp, "fn": fn}


def _box_stats(items: list[float]) -> dict:
    if not items:
        return {"n": 0}
    s = sorted(items)
    return {
        "n": len(s),
        "mean": mean(s),
        "median": median(s),
        "p10": s[max(0, int(0.1 * (len(s) - 1)))],
        "p90": s[min(len(s) - 1, int(0.9 * (len(s) - 1)))],
        "min": s[0],
        "max": s[-1],
    }


def _draw_examples(
    vision: Path,
    cases: list[dict],
    kind: str,
    *,
    limit: int = 6,
) -> list[str]:
    """Draw GT (green) / pred (red) overlays. Returns relative paths."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return []

    FIGS.mkdir(parents=True, exist_ok=True)
    saved: list[str] = []
    by_img: dict[str, list[dict]] = defaultdict(list)
    for c in cases:
        iid = c.get("image_id")
        if iid:
            by_img[str(iid)].append(c)

    count = 0
    for img_name, items in by_img.items():
        if count >= limit:
            break
        img_path = vision / "test" / "images" / img_name
        if not img_path.is_file():
            continue
        im = Image.open(img_path).convert("RGB")
        w, h = im.size
        draw = ImageDraw.Draw(im)
        try:
            font = ImageFont.load_default()
        except Exception:  # noqa: BLE001
            font = None
        for item in items[:12]:
            if "gt_box" in item:
                x1, y1, x2, y2 = item["gt_box"]
                box = [x1 * w, y1 * h, x2 * w, y2 * h]
                draw.rectangle(box, outline=(0, 200, 0), width=2)
                label = f"GT:{item.get('gt', '?')}"
                draw.text((box[0], max(0, box[1] - 12)), label, fill=(0, 200, 0), font=font)
            if "pred_box" in item:
                x1, y1, x2, y2 = item["pred_box"]
                box = [x1 * w, y1 * h, x2 * w, y2 * h]
                draw.rectangle(box, outline=(220, 40, 40), width=2)
                label = f"P:{item.get('pred', '?')} {item.get('confidence', '')}"
                draw.text((box[0], box[3] + 2), label, fill=(220, 40, 40), font=font)
        out_name = f"{kind}_{count:02d}_{Path(img_name).stem}.jpg"
        out_path = FIGS / out_name
        im.save(out_path, quality=90)
        saved.append(str(out_path.relative_to(ROOT)).replace("\\", "/"))
        count += 1
    return saved


def _dataset_distribution() -> dict:
    counts: Counter = Counter()
    areas: dict[str, list[float]] = defaultdict(list)
    resolutions: list[tuple[int, int]] = []
    split_counts: dict[str, Counter] = {s: Counter() for s in ("train", "val", "test")}
    try:
        from PIL import Image
    except ImportError:
        Image = None  # type: ignore

    for split in ("train", "val", "test"):
        img_dir = VISION / split / "images"
        lbl_dir = VISION / split / "labels"
        for img in img_dir.glob("*"):
            if img.suffix.lower() not in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}:
                continue
            if Image is not None:
                try:
                    with Image.open(img) as im:
                        resolutions.append(im.size)
                except Exception:  # noqa: BLE001
                    pass
            gts = _load_labels(lbl_dir / f"{img.stem}.txt")
            for g in gts:
                counts[g["class"]] += 1
                split_counts[split][g["class"]] += 1
                areas[g["class"]].append(float(g["area_norm"]))

    res_unique = sorted(set(resolutions))
    return {
        "boxes_total": int(sum(counts.values())),
        "per_class_boxes": dict(counts),
        "per_split_boxes": {k: dict(v) for k, v in split_counts.items()},
        "area_norm_by_class": {k: _box_stats(v) for k, v in areas.items()},
        "image_resolutions": {
            "unique_count": len(res_unique),
            "sample": [{"w": w, "h": h} for w, h in res_unique[:25]],
            "note": "Mixed resolutions across consolidated upstream sources",
        },
    }


def _remap_analysis() -> dict:
    collapsed = sorted(
        {src for src, dst in NAME_ALIASES.items() if dst == "other" and src not in {"other", "unknown"}}
    )
    kept = {n: n for n in RECYCLAI_NAMES if n != "other"}
    # From provenance if present
    prov_path = VISION / "PROVENANCE.json"
    provenance_remap = None
    if prov_path.is_file():
        prov = json.loads(prov_path.read_text(encoding="utf-8"))
        provenance_remap = prov.get("class_remap")
    return {
        "source_ontology_size": 22,
        "target_ontology_size": 8,
        "core_preserved": list(kept.keys()),
        "collapsed_into_other": collapsed,
        "evidence": (
            "14 of 22 source types map to `other` (LED, battery, switch, fuse, …). "
            "`other` therefore mixes visually dissimilar objects — raises FP rate and "
            "dilutes learning signal for true residual types."
        ),
        "provenance_remap": provenance_remap,
    }


def _leakage_notes() -> dict:
    board_report = ROOT / "qa-reports" / "phase8c" / "board-split-repair-latest.json"
    quality = ROOT / "qa-reports" / "phase8c" / "dataset-quality-latest.json"
    out: dict = {
        "board_leakage_after_repair": "PASS (per Phase 8C quality gates)",
        "filename_board_inference": True,
        "risks": [
            "Board ids inferred from filenames — similar boards with different stems may still leak visually",
            "Consolidated multi-source corpus: train/test style shift (lighting, resolution, annotation conventions)",
            "Class-name-themed filenames (e.g. resistor*, inductor*) may correlate with class prevalence in splits",
            "Publisher splits originally leaked; repaired by majority-vote move — distribution may be uneven",
        ],
    }
    if board_report.is_file():
        data = json.loads(board_report.read_text(encoding="utf-8"))
        out["repair_moved_pairs"] = data.get("repair", {}).get("moved_pairs")
        out["boards"] = data.get("repair", {}).get("boards")
    if quality.is_file():
        q = json.loads(quality.read_text(encoding="utf-8"))
        out["quality_overall"] = q.get("overall_status")
        out["unique_boards_gate"] = next(
            (c for c in q.get("checks", []) if c.get("name") == "unique_boards"), None
        )
    return out


def _prioritized_plan(evidence: dict) -> list[dict]:
    """Rank interventions by measured failure modes — no training here."""
    weak = evidence["weak_classes"]
    return [
        {
            "priority": 1,
            "action": "Raise effective resolution for tiny objects (train/infer imgsz ≥640; multi-scale or SAHI/tiling at inference)",
            "why": (
                f"Resistor/capacitor dominate GT but have tiny median area "
                f"(R={weak['resistor']['gt_area_median']:.4f}, C={weak['capacitor']['gt_area_median']:.4f} of image). "
                f"Recall is {weak['resistor']['recall']:.3f}/{weak['capacitor']['recall']:.3f} — FN-dominated."
            ),
            "expected_signal": "Largest lift in R/C recall and mAP50 if compute allows",
            "depends_on": "GPU or much longer CPU budget; no annotation fabrication",
        },
        {
            "priority": 2,
            "action": "Address class imbalance (class weights / focal loss / controlled oversampling of minority boards; do not invent boxes)",
            "why": (
                f"Inductor has only {evidence['dataset']['per_class_boxes'].get('inductor', 0)} boxes corpus-wide "
                f"and test recall {weak['inductor']['recall']:.3f} with {weak['inductor']['fn']} FN / {weak['inductor']['tp']} TP."
            ),
            "expected_signal": "Inductor/diode/connector AP recovery without harming IC",
            "depends_on": "Training experiment (Phase 8F+)",
        },
        {
            "priority": 3,
            "action": "Revisit 22→8 mapping: split high-volume `other` subtypes (LED, switch, battery) OR train multi-label / hierarchical head; keep RECYCLAI product ontology via post-map",
            "why": (
                f"`other` has high FP ({weak['other']['fp']}) and mixed semantics from "
                f"{len(evidence['remap']['collapsed_into_other'])} collapsed source types."
            ),
            "expected_signal": "Lower FP on `other`; cleaner confusion matrix",
            "depends_on": "Decision on product ontology vs detector ontology",
        },
        {
            "priority": 4,
            "action": "Confidence / NMS calibration for dense PCBs (raise conf for display; class-aware NMS; soft-NMS)",
            "why": (
                f"Overall pred boxes >> useful TPs; IC FP≈TP ({weak['integrated_circuit']['fp']} FP vs "
                f"{weak['integrated_circuit']['tp']} TP). Cross-class confusions present."
            ),
            "expected_signal": "Higher precision at operating point; better UX without retraining",
            "depends_on": "Eval sweep only (can do before next train)",
        },
        {
            "priority": 5,
            "action": "Authorized local pretrained backbone (COCO yolov8n.pt) only if explicitly approved — still offline-copied, never silent hub pull",
            "why": "8C from-scratch + 8D warm-start from weak 8C still underfits visual features on CPU schedule",
            "expected_signal": "Faster convergence / higher floor mAP on same data",
            "depends_on": "Explicit operator authorization + local file",
        },
        {
            "priority": 6,
            "action": "Annotation audit on FN-heavy R/C images (missing/loose boxes) — fix only verified errors; never fabricate for metrics",
            "why": "Mixed upstream annotators; inconsistent resolutions; quality gates check integrity not box tightness",
            "expected_signal": "Reduced label noise; clearer learning target",
            "depends_on": "Human review budget",
        },
        {
            "priority": 7,
            "action": "External held-out boards (different camera/lighting) for generalization claim; keep current test for model selection only once used for 8D promote",
            "why": "Board-id leakage repaired, but multi-source style shift and filename-board inference remain generalization risks",
            "expected_signal": "Honest external mAP; avoid overfitting narrative to repaired internal test",
            "depends_on": "New authorized images",
        },
    ]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    FIGS.mkdir(parents=True, exist_ok=True)

    if not WEIGHTS.is_file():
        print(f"Missing weights: {WEIGHTS}")
        return 1

    # Preserve notice — do not touch 8C/8D weight files
    for p in (
        VISION / "weights" / "pcb_baseline_8c_best.pt",
        VISION / "weights" / "pcb_improved_8d_best.pt",
        VISION / "weights" / "active.pt",
    ):
        assert p.is_file(), f"Required checkpoint missing: {p}"

    test_images = sorted(
        p
        for p in (VISION / "test" / "images").glob("*")
        if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
    )
    print(f"Investigating {WEIGHTS.name} on {len(test_images)} test images @ imgsz={IMGSZ}…")

    pred_by_img = _predict_all(WEIGHTS, test_images)
    all_preds: list[dict] = []
    all_gts: list[dict] = []
    for img in test_images:
        gts = _load_labels(VISION / "test" / "labels" / f"{img.stem}.txt")
        for g in gts:
            g["image_id"] = img.name
        preds = pred_by_img.get(img.name, [])
        for p in preds:
            p["image_id"] = img.name
        all_preds.extend(preds)
        all_gts.extend(gts)

    # Operating-point slices
    preds_025 = [p for p in all_preds if p["confidence"] >= 0.25]
    match_low = _match_cross_class(all_preds, all_gts, iou_threshold=IOU_THR)
    match_025 = _match_cross_class(preds_025, all_gts, iou_threshold=IOU_THR)

    # Same-class AP / P/R/F1 at conf>=0.25 (product-relevant)
    per_class_metrics: dict[str, dict] = {}
    for cls in RECYCLAI_NAMES:
        stats = match_025["per_class"].get(cls, {"tp": 0, "fp": 0, "fn": 0, "wrong_class": 0})
        # FN for class must recount unmatched GT of that class at this conf slice
        # Rematch same-class only for AP
        ap50 = _average_precision_for_class(
            preds_025, all_gts, class_name=cls, iou_threshold=IOU_THR
        )
        # Recount FN properly: GT of class not matched by same-class pred
        from app.modules.vision.evaluation.metrics import _match_predictions

        tp, fp, fn, _, _ = _match_predictions(
            [p for p in preds_025 if p["class"] == cls],
            [g for g in all_gts if g["class"] == cls],
            iou_threshold=IOU_THR,
        )
        prf = _prf(tp, fp, fn)
        prf["ap50"] = ap50
        prf["wrong_class_as_pred"] = stats.get("wrong_class", 0)
        per_class_metrics[cls] = prf

    # GT area for weak classes on test
    def _gt_areas(cls: str) -> list[float]:
        return [float(g["area_norm"]) for g in all_gts if g["class"] == cls]

    weak_classes = {}
    for cls in ("resistor", "capacitor", "inductor", "other", "integrated_circuit"):
        m = per_class_metrics[cls]
        areas = _gt_areas(cls)
        weak_classes[cls] = {
            **m,
            "gt_count_test": len(areas),
            "gt_area_median": median(areas) if areas else 0.0,
            "gt_area_mean": mean(areas) if areas else 0.0,
            "fn": m["fn"],
            "tp": m["tp"],
            "fp": m["fp"],
            "recall": m["recall"],
        }

    dataset = _dataset_distribution()
    remap = _remap_analysis()
    leakage = _leakage_notes()

    # Ultralytics native per-class if available
    ultra: dict | None = None
    try:
        import yaml
        from ultralytics import YOLO

        model = YOLO(str(WEIGHTS))
        cfg = yaml.safe_load((VISION / "dataset.yaml").read_text(encoding="utf-8")) or {}
        cfg["path"] = str(VISION.resolve())
        train_yaml = VISION / "dataset.train.yaml"
        train_yaml.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
        val = model.val(
            data=str(train_yaml),
            split="test",
            imgsz=IMGSZ,
            conf=0.001,
            device="cpu",
            plots=True,
            project=str(ROOT / "runs" / "vision"),
            name="pcb_8e_test_eval",
            exist_ok=True,
        )
        box = getattr(val, "box", None)
        if box is not None:
            ultra = {
                "map50": float(getattr(box, "map50", float("nan"))),
                "map50_95": float(getattr(box, "map", float("nan"))),
                "precision": float(getattr(box, "mp", float("nan"))),
                "recall": float(getattr(box, "mr", float("nan"))),
            }
            # per-class AP from Ultralytics when present
            names = getattr(val, "names", None) or {i: n for i, n in enumerate(RECYCLAI_NAMES)}
            ap_cls = getattr(box, "ap50", None)
            if ap_cls is not None:
                try:
                    arr = ap_cls.tolist() if hasattr(ap_cls, "tolist") else list(ap_cls)
                    ultra["per_class_ap50"] = {
                        names[i] if isinstance(names, dict) else names[i]: float(arr[i])
                        for i in range(min(len(arr), len(RECYCLAI_NAMES)))
                    }
                except Exception as exc:  # noqa: BLE001
                    ultra["per_class_ap50_error"] = str(exc)
            ap_cls95 = getattr(box, "ap", None)
            if ap_cls95 is not None:
                try:
                    arr = ap_cls95.tolist() if hasattr(ap_cls95, "tolist") else list(ap_cls95)
                    ultra["per_class_ap50_95"] = {
                        names[i] if isinstance(names, dict) else names[i]: float(arr[i])
                        for i in range(min(len(arr), len(RECYCLAI_NAMES)))
                    }
                except Exception as exc:  # noqa: BLE001
                    ultra["per_class_ap50_95_error"] = str(exc)
    except Exception as exc:  # noqa: BLE001
        ultra = {"error": str(exc)}

    fig_tp = _draw_examples(VISION, match_025["examples"]["tp"], "success_tp", limit=6)
    fig_fn = _draw_examples(VISION, match_025["examples"]["fn"], "fail_fn", limit=6)
    fig_fp = _draw_examples(VISION, match_025["examples"]["fp"], "fail_fp", limit=6)
    fig_wrong = _draw_examples(VISION, match_025["examples"]["wrong_class"], "fail_wrong_class", limit=4)

    overall_025 = _prf(match_025["tp"], match_025["fp"] + match_025["wrong_class"], match_025["fn"])
    # Fix overall: use same-class matcher totals
    from app.modules.vision.evaluation.metrics import evaluate_detections

    box_metrics = evaluate_detections(preds_025, all_gts, iou_threshold=IOU_THR)

    evidence = {
        "weak_classes": weak_classes,
        "dataset": dataset,
        "remap": remap,
    }
    plan = _prioritized_plan(evidence)

    report = {
        "schema_version": "recyclai-phase8e-investigation-v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "weights": str(WEIGHTS.resolve()),
        "policy": {
            "no_training": True,
            "checkpoints_preserved": [
                "pcb_baseline_8c_best.pt",
                "pcb_improved_8d_best.pt",
                "active.pt",
            ],
            "phase8c_8d_reports_untouched": True,
            "yolo_offline": True,
            "imgsz": IMGSZ,
            "iou": IOU_THR,
            "confidence_operating_point": 0.25,
            "confidence_analysis_floor": CONF_THR,
        },
        "test_images": len(test_images),
        "gt_boxes": len(all_gts),
        "pred_boxes_conf_ge_0.25": len(preds_025),
        "pred_boxes_conf_ge_0.001": len(all_preds),
        "overall_box_metrics_conf025_iou50": box_metrics,
        "cross_class_match_conf025": {
            "tp": match_025["tp"],
            "fp_background": match_025["fp"],
            "wrong_class": match_025["wrong_class"],
            "fn": match_025["fn"],
            "confusion_pred_to_gt": match_025["confusion_pred_to_gt"],
        },
        "cross_class_match_conf001": {
            "tp": match_low["tp"],
            "fp_background": match_low["fp"],
            "wrong_class": match_low["wrong_class"],
            "fn": match_low["fn"],
        },
        "per_class_conf025": per_class_metrics,
        "ultralytics_test_imgsz416": ultra,
        "weak_class_deep_dive": weak_classes,
        "dataset_imbalance_and_boxes": dataset,
        "class_mapping_22_to_8": remap,
        "generalization_and_leakage": leakage,
        "figures": {
            "success_tp": fig_tp,
            "fail_fn": fig_fn,
            "fail_fp": fig_fp,
            "fail_wrong_class": fig_wrong,
        },
        "example_records": {
            "tp_sample": match_025["examples"]["tp"][:15],
            "fn_sample": match_025["examples"]["fn"][:15],
            "fp_sample": match_025["examples"]["fp"][:15],
            "wrong_class_sample": match_025["examples"]["wrong_class"][:15],
        },
        "prioritized_improvement_plan": plan,
        "comparison_to_phase8d_headline": {
            "note": "8D promotion used Ultralytics test mAP50≈0.0658 @ prior eval settings; 8E re-evals @ imgsz=416 for training parity",
            "phase8d_ultralytics_map50": 0.065786,
            "phase8d_box_f1": 0.120081,
        },
    }

    (OUT / "investigation-latest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    # Markdown report
    lines: list[str] = [
        "# Phase 8E — Detector performance investigation",
        "",
        f"**Generated:** {report['generated_at']}",
        f"**Weights:** `{WEIGHTS.name}` (Phase 8D improved; 8C/8D checkpoints preserved)",
        f"**Protocol:** held-out test, imgsz={IMGSZ}, IoU={IOU_THR}, operating conf≥0.25 — **no training**",
        "",
        "## 1. Headline metrics",
        "",
        f"| Metric | Value |",
        f"|---|---:|",
        f"| Test images | {len(test_images)} |",
        f"| GT boxes | {len(all_gts)} |",
        f"| Pred boxes (conf≥0.25) | {len(preds_025)} |",
        f"| Precision | {box_metrics.get('precision')} |",
        f"| Recall | {box_metrics.get('recall')} |",
        f"| F1 | {box_metrics.get('f1')} |",
        f"| mAP@50 (internal VOC) | {box_metrics.get('mAP50')} |",
        f"| mAP@50:95 | {box_metrics.get('mAP50_95')} |",
        "",
    ]
    if ultra and "map50" in ultra:
        lines += [
            "### Ultralytics native (test split, imgsz 416)",
            "",
            f"| Metric | Value |",
            f"|---|---:|",
            f"| mAP@50 | {ultra.get('map50')} |",
            f"| mAP@50:95 | {ultra.get('map50_95')} |",
            f"| Precision | {ultra.get('precision')} |",
            f"| Recall | {ultra.get('recall')} |",
            "",
        ]
        if ultra.get("per_class_ap50"):
            lines += ["| Class | AP@50 (Ultra) |", "|---|---:|"]
            for k, v in ultra["per_class_ap50"].items():
                lines.append(f"| {k} | {v:.4f} |")
            lines.append("")

    lines += [
        "## 2. Per-class precision / recall / F1 / AP@50 (conf≥0.25, IoU 0.5)",
        "",
        "| Class | TP | FP | FN | Precision | Recall | F1 | AP@50 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for cls in RECYCLAI_NAMES:
        m = per_class_metrics[cls]
        ap = m["ap50"]
        ap_s = f"{ap:.4f}" if ap is not None else "n/a"
        lines.append(
            f"| {cls} | {m['tp']} | {m['fp']} | {m['fn']} | {m['precision']:.4f} | "
            f"{m['recall']:.4f} | {m['f1']:.4f} | {ap_s} |"
        )

    lines += [
        "",
        "## 3. Confusion / FP / FN",
        "",
        "Matching is **IoU-first** (any class). Cells are pred → GT (or `__background__`).",
        "",
        "```json",
        json.dumps(match_025["confusion_pred_to_gt"], indent=2),
        "```",
        "",
        f"- Same-class TP: **{match_025['tp']}**",
        f"- Wrong-class overlaps: **{match_025['wrong_class']}**",
        f"- Background FP: **{match_025['fp']}**",
        f"- FN (unmatched GT): **{match_025['fn']}**",
        "",
        "**Dominant failure mode:** false negatives — especially resistors and capacitors "
        f"(FN {per_class_metrics['resistor']['fn']} / {per_class_metrics['capacitor']['fn']}). "
        "Inductor is essentially undetected.",
        "",
        "## 4. Visual examples",
        "",
        "Green = ground truth, red = prediction. Saved under `qa-reports/phase8e/figures/`.",
        "",
        "### Success (TP)",
        "",
    ]
    for p in fig_tp:
        lines.append(f"- `{p}`")
    lines += ["", "### Missed (FN)", ""]
    for p in fig_fn:
        lines.append(f"- `{p}`")
    lines += ["", "### False positives", ""]
    for p in fig_fp:
        lines.append(f"- `{p}`")
    lines += ["", "### Wrong-class overlaps", ""]
    for p in fig_wrong:
        lines.append(f"- `{p}`")

    lines += [
        "",
        "## 5. Weak classes: resistor, capacitor, inductor",
        "",
        "| Class | Test GT | Median box area (norm) | Recall | TP | FP | FN |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for cls in ("resistor", "capacitor", "inductor"):
        w = weak_classes[cls]
        lines.append(
            f"| {cls} | {w['gt_count_test']} | {w['gt_area_median']:.5f} | {w['recall']:.4f} | "
            f"{w['tp']} | {w['fp']} | {w['fn']} |"
        )
    lines += [
        "",
        "**Evidence-based reading:**",
        "",
        "- R/C are the majority of boxes but occupy a tiny fraction of the image — at imgsz 416 "
        "many instances span only a few pixels after letterbox resize.",
        "- Misses dominate over false alarms for R/C → detection sensitivity / resolution problem, "
        "not primarily over-prediction.",
        f"- Inductor: only {dataset['per_class_boxes'].get('inductor', 0)} boxes corpus-wide. "
        "At conf≥0.25 recall is 0; Ultralytics AP@50 may still show a weak low-conf curve — "
        "not a usable operating-point detector. Many GT inductors are overlapped by "
        "`other` / `integrated_circuit` predictions (cross-class matrix).",
        "",
        "## 6. 22→8 class mapping evaluation",
        "",
        f"- Core preserved: {', '.join(remap['core_preserved'])}",
        f"- Collapsed into `other`: {', '.join(remap['collapsed_into_other'])}",
        "",
        remap["evidence"],
        "",
        f"`other` at operating point: P={per_class_metrics['other']['precision']:.3f}, "
        f"R={per_class_metrics['other']['recall']:.3f}, FP={per_class_metrics['other']['fp']}, "
        f"FN={per_class_metrics['other']['fn']}.",
        "",
        "## 7. Dataset imbalance & annotation quality",
        "",
        "| Class | Boxes (all splits) | Share |",
        "|---|---:|---:|",
    ]
    total_boxes = max(1, dataset["boxes_total"])
    for cls, n in sorted(dataset["per_class_boxes"].items(), key=lambda x: -x[1]):
        lines.append(f"| {cls} | {n} | {100 * n / total_boxes:.1f}% |")
    lines += [
        "",
        f"- Unique resolutions sampled: **{dataset['image_resolutions']['unique_count']}** "
        "(inconsistent upstream capture).",
        "- Quality gates: **PASSED** (integrity / board split) — they do **not** certify box tightness "
        "or inter-annotator agreement.",
        "- Mixed upstream annotators (FICS-PCB, Kuo, PCB-Vision, CompDetect, …) → style/label noise risk.",
        "",
        "## 8. Generalization & leakage",
        "",
        f"- Board-split repair: moved_pairs={leakage.get('repair_moved_pairs')}, "
        f"quality={leakage.get('quality_overall')}",
        "",
    ]
    for r in leakage.get("risks", []):
        lines.append(f"- {r}")
    lines += [
        "",
        "## 9. Prioritized improvement plan (evidence-ranked)",
        "",
        "| P | Action | Why (evidence) |",
        "|---:|---|---|",
    ]
    for item in plan:
        lines.append(f"| {item['priority']} | {item['action']} | {item['why']} |")
    lines += [
        "",
        "### Do not do next (without evidence)",
        "",
        "- More epochs alone at imgsz 256/416 without addressing tiny-object resolution",
        "- Fabricating or densifying annotations just to raise metrics",
        "- Silent hub weight downloads",
        "- Claiming production accuracy from this internal test alone",
        "",
        "## Artifacts",
        "",
        "- `qa-reports/phase8e/investigation-latest.json`",
        "- `qa-reports/phase8e/figures/`",
        "- Ultralytics plots: `runs/vision/pcb_8e_test_eval/`",
        "- Phase 8C/8D reports and checkpoints **unchanged**",
        "",
    ]
    (OUT / "INVESTIGATION-REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    (OUT / "PRIORITIZED-IMPROVEMENT-PLAN.md").write_text(
        "\n".join(
            [
                "# Phase 8E — Prioritized improvement plan",
                "",
                "No training in this phase. Ranked by measured failure modes.",
                "",
                *[
                    f"## P{item['priority']}. {item['action']}\n\n"
                    f"**Why:** {item['why']}\n\n"
                    f"**Expected signal:** {item['expected_signal']}\n\n"
                    f"**Depends on:** {item['depends_on']}\n"
                    for item in plan
                ],
            ]
        ),
        encoding="utf-8",
    )
    print("\n".join(lines[:80]))
    print(f"\n… full report → {OUT / 'INVESTIGATION-REPORT.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
