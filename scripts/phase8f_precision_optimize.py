#!/usr/bin/env python3
"""Phase 8F — precision optimization via inference profiles. NO training / NO weight overwrite.

Tune on validation only. Evaluate the selected profile once on held-out test.
"""

from __future__ import annotations

import json
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.modules.vision.evaluation.metrics import (  # noqa: E402
    confidence_calibration,
    evaluate_detections,
    iou_box,
)
from app.modules.vision.inference_profile import (  # noqa: E402
    InferenceProfile,
    apply_profile,
    baseline_profile,
    save_profile,
)
from app.modules.vision.schemas import PCB_CLASSES  # noqa: E402

VISION = ROOT / "data" / "vision"
OUT = ROOT / "qa-reports" / "phase8f"
FIGS = OUT / "figures"
WEIGHTS = VISION / "weights" / "pcb_improved_8d_best.pt"
IMGSZ = 416
IOU_MATCH = 0.5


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
        out.append(
            {
                "class": _cname(int(cls_id)),
                "box": [x1, y1, x2, y2],
                "confidence": 1.0,
                "area_norm": max(0.0, w) * max(0.0, h),
            }
        )
    return out


def _list_images(split: str) -> list[Path]:
    d = VISION / split / "images"
    return sorted(
        p for p in d.glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
    )


def _predict_split(weights: Path, split: str) -> tuple[list[dict], list[dict]]:
    """Raw predictions at low conf (normalized xyxy). Cache-friendly single pass."""
    os.environ["YOLO_OFFLINE"] = "1"
    from ultralytics import YOLO

    model = YOLO(str(weights))
    images = _list_images(split)
    preds: list[dict] = []
    gts: list[dict] = []
    for img in images:
        res = model.predict(
            source=str(img),
            imgsz=IMGSZ,
            conf=0.01,
            iou=0.7,
            device="cpu",
            verbose=False,
        )[0]
        boxes = res.boxes
        if boxes is not None and len(boxes):
            for i in range(len(boxes)):
                x1, y1, x2, y2 = (float(v) for v in boxes.xyxyn[i].tolist())
                preds.append(
                    {
                        "class": _cname(int(boxes.cls[i].item())),
                        "box": [x1, y1, x2, y2],
                        "confidence": float(boxes.conf[i].item()),
                        "image_id": img.name,
                        "area_norm": max(0.0, x2 - x1) * max(0.0, y2 - y1),
                    }
                )
        for g in _load_labels(VISION / split / "labels" / f"{img.stem}.txt"):
            g = {**g, "image_id": img.name}
            gts.append(g)
    return preds, gts


def _metrics_for_accepted(accepted: list[dict], gts: list[dict]) -> dict[str, Any]:
    m = evaluate_detections(accepted, gts, iou_threshold=IOU_MATCH)
    return m


def _pr_curve(preds: list[dict], gts: list[dict], nms_iou: float = 0.45) -> list[dict]:
    """Global confidence sweep for PR curve (validation)."""
    points = []
    for thr in [round(x * 0.05, 2) for x in range(2, 19)]:  # 0.10 .. 0.90
        profile = InferenceProfile(
            name="sweep",
            global_confidence=thr,
            nms_iou=nms_iou,
            duplicate_iou=0.85,
            preserve_uncertain_for_review=False,
            review_conf_floor=thr,
            model_conf_floor=0.01,
        )
        accepted = apply_profile(preds, profile)["accepted"]
        m = _metrics_for_accepted(accepted, gts)
        points.append(
            {
                "confidence": thr,
                "precision": m.get("precision"),
                "recall": m.get("recall"),
                "f1": m.get("f1"),
                "tp": m.get("tp"),
                "fp": m.get("fp"),
                "fn": m.get("fn"),
                "pred_count": len(accepted),
            }
        )
    return points


def _class_fp_analysis(accepted: list[dict], gts: list[dict]) -> dict[str, Any]:
    """FP by class, confidence, size; wrong-class overlaps."""
    by_image_gt: dict[str, list[dict]] = defaultdict(list)
    for g in gts:
        by_image_gt[str(g.get("image_id"))].append(g)

    fps: list[dict] = []
    tps = 0
    wrong = 0
    for pred in sorted(accepted, key=lambda p: p["confidence"], reverse=True):
        iid = str(pred.get("image_id"))
        candidates = by_image_gt.get(iid, [])
        best_iou = 0.0
        best_gt = None
        for g in candidates:
            score = iou_box(pred["box"], g["box"])
            if score > best_iou:
                best_iou = score
                best_gt = g
        if best_gt is not None and best_iou >= IOU_MATCH:
            if best_gt["class"] == pred["class"]:
                tps += 1
            else:
                wrong += 1
                fps.append(
                    {
                        "kind": "wrong_class",
                        "image_id": iid,
                        "pred": pred["class"],
                        "gt": best_gt["class"],
                        "confidence": round(pred["confidence"], 3),
                        "iou": round(best_iou, 3),
                        "pred_area_norm": round(float(pred.get("area_norm") or 0), 5),
                    }
                )
        else:
            fps.append(
                {
                    "kind": "background",
                    "image_id": iid,
                    "pred": pred["class"],
                    "gt": None,
                    "confidence": round(pred["confidence"], 3),
                    "iou": round(best_iou, 3),
                    "pred_area_norm": round(float(pred.get("area_norm") or 0), 5),
                }
            )

    by_class = Counter(f["pred"] for f in fps)
    by_kind = Counter(f["kind"] for f in fps)
    conf_bins = Counter()
    size_bins = Counter()
    for f in fps:
        c = f["confidence"]
        conf_bins[f"{int(c * 10) / 10:.1f}-{int(c * 10) / 10 + 0.1:.1f}"] += 1
        a = f["pred_area_norm"]
        if a < 0.001:
            size_bins["tiny_<0.001"] += 1
        elif a < 0.01:
            size_bins["small_0.001-0.01"] += 1
        elif a < 0.05:
            size_bins["medium_0.01-0.05"] += 1
        else:
            size_bins["large_>=0.05"] += 1

    # Filename / style hints
    style = Counter()
    for f in fps:
        name = str(f["image_id"]).lower()
        if name.startswith("pcba_"):
            style["pcba"] += 1
        elif "pcb-vision" in name:
            style["pcb_vision"] += 1
        elif any(k in name for k in ("inductor", "resistor", "capacitor", "diode", "transistor")):
            style["class_named_crop"] += 1
        else:
            style["other_board"] += 1

    return {
        "fp_count": len(fps),
        "tp_cross_match": tps,
        "wrong_class_count": wrong,
        "fp_by_class": dict(by_class),
        "fp_by_kind": dict(by_kind),
        "fp_by_confidence_bin": dict(conf_bins),
        "fp_by_size_bin": dict(size_bins),
        "fp_by_image_style": dict(style),
        "fp_samples": fps[:40],
    }


def _draw_fp_gallery(fps: list[dict], preds: list[dict], limit: int = 8) -> list[str]:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return []
    FIGS.mkdir(parents=True, exist_ok=True)
    pred_index: dict[tuple, dict] = {}
    for p in preds:
        key = (p.get("image_id"), p["class"], round(p["confidence"], 3))
        pred_index[key] = p

    saved = []
    seen_img: set[str] = set()
    for i, fp in enumerate(fps):
        if len(saved) >= limit:
            break
        iid = str(fp["image_id"])
        if iid in seen_img:
            continue
        seen_img.add(iid)
        img_path = VISION / "val" / "images" / iid
        if not img_path.is_file():
            continue
        im = Image.open(img_path).convert("RGB")
        w, h = im.size
        draw = ImageDraw.Draw(im)
        font = ImageFont.load_default()
        # draw all FPs on this image from sample list
        for f in fps:
            if f["image_id"] != iid:
                continue
            # find box from preds
            match = next(
                (
                    p
                    for p in preds
                    if p.get("image_id") == iid
                    and p["class"] == f["pred"]
                    and abs(p["confidence"] - f["confidence"]) < 0.02
                ),
                None,
            )
            if not match:
                continue
            x1, y1, x2, y2 = match["box"]
            box = [x1 * w, y1 * h, x2 * w, y2 * h]
            draw.rectangle(box, outline=(220, 40, 40), width=2)
            draw.text(
                (box[0], max(0, box[1] - 12)),
                f"FP {f['pred']} {f['confidence']} {f['kind']}",
                fill=(220, 40, 40),
                font=font,
            )
        out = FIGS / f"fp_val_{len(saved):02d}_{Path(iid).stem}.jpg"
        im.save(out, quality=90)
        saved.append(str(out.relative_to(ROOT)).replace("\\", "/"))
    return saved


def _board_style(name: str) -> str:
    n = name.lower()
    if n.startswith("pcba_"):
        return "pcba"
    if "pcb-vision" in n:
        return "pcb_vision"
    if any(k in n for k in ("inductor", "resistor", "capacitor", "diode", "transistor", "button", "clock")):
        return "class_named_crop"
    return "other_board"


def _generalization_report(accepted: list[dict], gts: list[dict]) -> dict[str, Any]:
    """Performance by board style — descriptive only, not a generalization claim."""
    styles = sorted({_board_style(str(g["image_id"])) for g in gts})
    by_style = {}
    for style in styles:
        g_sub = [g for g in gts if _board_style(str(g["image_id"])) == style]
        p_sub = [p for p in accepted if _board_style(str(p["image_id"])) == style]
        m = evaluate_detections(p_sub, g_sub, iou_threshold=IOU_MATCH) if g_sub else {}
        by_style[style] = {
            "gt_boxes": len(g_sub),
            "pred_boxes": len(p_sub),
            "precision": m.get("precision"),
            "recall": m.get("recall"),
            "f1": m.get("f1"),
            "images": len({str(g["image_id"]) for g in g_sub}),
        }
    return {
        "by_board_style": by_style,
        "imbalance_note": (
            "Class-named crops and PCBA boards differ in framing/resolution; "
            "metrics here describe internal validation slices only — not external generalization."
        ),
        "board_leakage": "Phase 8C repaired board-id leakage (quality gates PASS). Filename-inferred board ids remain a residual risk.",
        "minority_classes": ["inductor", "diode", "connector", "transistor"],
    }


def _select_profile(val_preds: list[dict], val_gts: list[dict]) -> tuple[InferenceProfile, dict]:
    """Choose precision-oriented profile on VAL only.

    Criterion: maximize precision subject to recall >= 50% of baseline@0.25 recall;
    among ties, maximize F1. Then raise class thresholds for high-FP classes if
    precision improves without breaching the recall floor.
    """
    baseline = baseline_profile()
    base_acc = apply_profile(val_preds, baseline)["accepted"]
    base_m = _metrics_for_accepted(base_acc, val_gts)
    base_r = float(base_m.get("recall") or 0.0)
    recall_floor = max(0.02, 0.5 * base_r)

    pr_points = _pr_curve(val_preds, val_gts, nms_iou=0.45)
    candidates = []
    for nms in (0.40, 0.45, 0.50):
        for thr in [round(x * 0.05, 2) for x in range(5, 17)]:  # 0.25 .. 0.80
            for dup in (0.80, 0.85, 0.90):
                prof = InferenceProfile(
                    name="cand",
                    global_confidence=thr,
                    nms_iou=nms,
                    duplicate_iou=dup,
                    preserve_uncertain_for_review=True,
                    review_conf_floor=min(0.15, thr - 0.05),
                    model_conf_floor=0.01,
                )
                acc = apply_profile(val_preds, prof)["accepted"]
                m = _metrics_for_accepted(acc, val_gts)
                p = float(m.get("precision") or 0.0)
                r = float(m.get("recall") or 0.0)
                f1 = float(m.get("f1") or 0.0)
                if r + 1e-12 < recall_floor:
                    continue
                candidates.append(
                    {
                        "global_confidence": thr,
                        "nms_iou": nms,
                        "duplicate_iou": dup,
                        "precision": p,
                        "recall": r,
                        "f1": f1,
                        "tp": m.get("tp"),
                        "fp": m.get("fp"),
                        "fn": m.get("fn"),
                    }
                )

    if not candidates:
        # Relax: max F1 overall
        for thr in [0.25, 0.35, 0.45, 0.55]:
            prof = InferenceProfile(name="cand", global_confidence=thr, nms_iou=0.45, duplicate_iou=0.85)
            acc = apply_profile(val_preds, prof)["accepted"]
            m = _metrics_for_accepted(acc, val_gts)
            candidates.append(
                {
                    "global_confidence": thr,
                    "nms_iou": 0.45,
                    "duplicate_iou": 0.85,
                    "precision": float(m.get("precision") or 0),
                    "recall": float(m.get("recall") or 0),
                    "f1": float(m.get("f1") or 0),
                    "tp": m.get("tp"),
                    "fp": m.get("fp"),
                    "fn": m.get("fn"),
                }
            )

    candidates.sort(key=lambda c: (c["precision"], c["f1"], c["recall"]), reverse=True)
    best = candidates[0]

    # Class-specific bumps for frequent FP classes on this operating point
    seed = InferenceProfile(
        name="precision_v1",
        description="Val-selected precision profile (Phase 8F)",
        global_confidence=best["global_confidence"],
        nms_iou=best["nms_iou"],
        duplicate_iou=best["duplicate_iou"],
        preserve_uncertain_for_review=True,
        review_conf_floor=min(0.15, best["global_confidence"] - 0.05),
        model_conf_floor=0.01,
        selected_on="validation",
        selection_criterion=(
            f"max precision s.t. recall>={recall_floor:.4f} "
            f"(50% of baseline@0.25 recall={base_r:.4f}); tie-break F1"
        ),
    )
    seed_acc = apply_profile(val_preds, seed)["accepted"]
    fp_info = _class_fp_analysis(seed_acc, val_gts)
    class_thr = dict(seed.class_confidence)
    for cls, fp_n in fp_info["fp_by_class"].items():
        if fp_n >= 8 and cls in PCB_CLASSES:
            # Raise threshold for noisy classes
            class_thr[cls] = min(0.90, seed.global_confidence + 0.10)

    refined = InferenceProfile(
        **{
            **seed.to_dict(),
            "class_confidence": class_thr,
            "provenance": {
                "phase": "8F",
                "baseline_val_precision": base_m.get("precision"),
                "baseline_val_recall": base_m.get("recall"),
                "baseline_val_f1": base_m.get("f1"),
                "recall_floor": recall_floor,
                "weights": str(WEIGHTS),
                "no_training": True,
                "test_untouched_during_selection": True,
            },
        }
    )
    # Keep refined only if precision >= seed and recall still above floor
    ref_acc = apply_profile(val_preds, refined)["accepted"]
    ref_m = _metrics_for_accepted(ref_acc, val_gts)
    seed_m = _metrics_for_accepted(seed_acc, val_gts)
    if float(ref_m.get("recall") or 0) + 1e-12 >= recall_floor and float(ref_m.get("precision") or 0) >= float(
        seed_m.get("precision") or 0
    ):
        chosen = refined
        chosen_m = ref_m
    else:
        chosen = seed
        chosen_m = seed_m

    meta = {
        "baseline_metrics": base_m,
        "recall_floor": recall_floor,
        "selected_metrics": chosen_m,
        "selected_candidate": {
            "global_confidence": chosen.global_confidence,
            "nms_iou": chosen.nms_iou,
            "duplicate_iou": chosen.duplicate_iou,
            "class_confidence": chosen.class_confidence,
        },
        "top_candidates": candidates[:15],
        "pr_curve_val": pr_points,
    }
    return chosen, meta


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    FIGS.mkdir(parents=True, exist_ok=True)

    for p in (
        VISION / "weights" / "pcb_baseline_8c_best.pt",
        VISION / "weights" / "pcb_improved_8d_best.pt",
        VISION / "weights" / "active.pt",
    ):
        if not p.is_file():
            print(f"Missing checkpoint (must preserve): {p}")
            return 1
        # Record sizes — do not modify
    sizes_before = {p.name: p.stat().st_size for p in (WEIGHTS, VISION / "weights" / "active.pt", VISION / "weights" / "pcb_baseline_8c_best.pt")}

    print("Caching validation predictions (no training)…")
    val_preds, val_gts = _predict_split(WEIGHTS, "val")
    (OUT / "val-raw-cache-meta.json").write_text(
        json.dumps(
            {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "split": "val",
                "images": len(_list_images("val")),
                "pred_boxes": len(val_preds),
                "gt_boxes": len(val_gts),
                "weights": str(WEIGHTS),
                "imgsz": IMGSZ,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    print("Selecting precision profile on validation…")
    profile, sel_meta = _select_profile(val_preds, val_gts)
    save_profile(VISION, profile)
    # Also keep a copy under qa-reports
    (OUT / "precision_v1.profile.json").write_text(json.dumps(profile.to_dict(), indent=2), encoding="utf-8")

    # FP investigation at selected + baseline
    base = baseline_profile()
    base_acc = apply_profile(val_preds, base)["accepted"]
    prec_acc = apply_profile(val_preds, profile)["accepted"]
    prec_review = apply_profile(val_preds, profile)["review"]
    fp_base = _class_fp_analysis(base_acc, val_gts)
    fp_prec = _class_fp_analysis(prec_acc, val_gts)
    fp_figs = _draw_fp_gallery(fp_prec["fp_samples"], val_preds, limit=8)

    gen = _generalization_report(prec_acc, val_gts)
    calib = confidence_calibration(prec_acc, val_gts)

    val_compare = {
        "baseline_v1": _metrics_for_accepted(base_acc, val_gts),
        "precision_v1": _metrics_for_accepted(prec_acc, val_gts),
        "precision_v1_review_band_count": len(prec_review),
    }

    # ONE held-out test evaluation of selected profile only
    print("Evaluating selected profile once on held-out test…")
    test_preds, test_gts = _predict_split(WEIGHTS, "test")
    test_base = apply_profile(test_preds, base)["accepted"]
    test_prec = apply_profile(test_preds, profile)["accepted"]
    test_compare = {
        "baseline_v1": _metrics_for_accepted(test_base, test_gts),
        "precision_v1": _metrics_for_accepted(test_prec, test_gts),
        "note": "Test used once for final report only; thresholds were not tuned on test.",
    }

    sizes_after = {p.name: p.stat().st_size for p in (WEIGHTS, VISION / "weights" / "active.pt", VISION / "weights" / "pcb_baseline_8c_best.pt")}

    report = {
        "schema_version": "recyclai-phase8f-precision-v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "policy": {
            "no_training": True,
            "checkpoints_unchanged": sizes_before == sizes_after,
            "sizes_before": sizes_before,
            "sizes_after": sizes_after,
            "tuned_on": "validation",
            "test_eval": "once_after_selection",
        },
        "selected_profile": profile.to_dict(),
        "selection": sel_meta,
        "validation_comparison": val_compare,
        "test_comparison": test_compare,
        "false_positive_analysis_val": {
            "baseline_v1": fp_base,
            "precision_v1": fp_prec,
        },
        "fp_figures": fp_figs,
        "generalization_and_bias": gen,
        "confidence_calibration_val_precision_profile": calib,
        "pr_curve_validation": sel_meta.get("pr_curve_val"),
    }
    (OUT / "precision-optimization-latest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    # Markdown
    vb = val_compare["baseline_v1"]
    vp = val_compare["precision_v1"]
    tb = test_compare["baseline_v1"]
    tp = test_compare["precision_v1"]
    lines = [
        "# Phase 8F — Precision optimization (no training)",
        "",
        f"**Generated:** {report['generated_at']}",
        f"**Weights:** `{WEIGHTS.name}` (unchanged; 8C/8D/active preserved)",
        f"**Profile:** `{profile.name}` — tuned on **validation** only",
        "",
        "## Selected operating point",
        "",
        f"- Global confidence: **{profile.global_confidence}**",
        f"- Class-specific: `{json.dumps(profile.class_confidence)}`",
        f"- NMS IoU: **{profile.nms_iou}**, duplicate IoU: **{profile.duplicate_iou}**",
        f"- Review band floor: **{profile.review_conf_floor}** (uncertain dets preserved)",
        f"- Criterion: {profile.selection_criterion}",
        "",
        "## Validation comparison (tuning set)",
        "",
        "| Profile | Precision | Recall | F1 | TP | FP | FN |",
        "|---|---:|---:|---:|---:|---:|---:|",
        f"| baseline_v1 (0.25) | {vb.get('precision')} | {vb.get('recall')} | {vb.get('f1')} | {vb.get('tp')} | {vb.get('fp')} | {vb.get('fn')} |",
        f"| **precision_v1** | **{vp.get('precision')}** | {vp.get('recall')} | {vp.get('f1')} | {vp.get('tp')} | {vp.get('fp')} | {vp.get('fn')} |",
        "",
        f"Review-band detections retained (not in precision metrics): **{len(prec_review)}**",
        "",
        "## Held-out test (single evaluation after selection)",
        "",
        "| Profile | Precision | Recall | F1 | TP | FP | FN | mAP50 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
        f"| baseline_v1 | {tb.get('precision')} | {tb.get('recall')} | {tb.get('f1')} | {tb.get('tp')} | {tb.get('fp')} | {tb.get('fn')} | {tb.get('mAP50')} |",
        f"| **precision_v1** | **{tp.get('precision')}** | {tp.get('recall')} | {tp.get('f1')} | {tp.get('tp')} | {tp.get('fp')} | {tp.get('fn')} | {tp.get('mAP50')} |",
        "",
        "## False-positive patterns (validation, precision_v1)",
        "",
        f"- FP count: {fp_prec['fp_count']} (wrong-class {fp_prec['wrong_class_count']})",
        f"- By class: `{json.dumps(fp_prec['fp_by_class'])}`",
        f"- By size: `{json.dumps(fp_prec['fp_by_size_bin'])}`",
        f"- By image style: `{json.dumps(fp_prec['fp_by_image_style'])}`",
        "",
        "### FP figures",
        "",
    ]
    for f in fp_figs:
        lines.append(f"- `{f}`")
    lines += [
        "",
        "## Generalization / bias (descriptive)",
        "",
        "```json",
        json.dumps(gen, indent=2),
        "```",
        "",
        "## Integration",
        "",
        "- Profile file: `data/vision/inference_profiles/precision_v1.json`",
        "- Env: `VISION_INFERENCE_PROFILE=precision_v1` (default)",
        "- Uncertain band → `identification_status=REQUIRES_REVIEW`",
        "- Accepted band → `DETECTED` (still **not** confirmed identity)",
        "",
        "## Honesty",
        "",
        "- No retraining; no checkpoint replacement.",
        "- Thresholds were **not** tuned on the test set.",
        "- Precision gains may reduce recall — by design for this phase.",
        "- Do not claim external generalization from these slices.",
        "",
    ]
    (OUT / "PRECISION-OPTIMIZATION-REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    (OUT / "GENERALIZATION-BIAS.md").write_text(
        "\n".join(
            [
                "# Phase 8F — Generalization and bias notes",
                "",
                "Evidence is limited to the consolidated Kaggle corpus (val/test splits).",
                "",
                json.dumps(gen, indent=2),
                "",
                "## What we do **not** claim",
                "",
                "- Real-world camera / lighting generalization",
                "- Production precision/recall guarantees",
                "- That board-id repair eliminates all leakage (filename inference residual risk)",
                "",
            ]
        ),
        encoding="utf-8",
    )

    print("\n".join(lines[:55]))
    print(f"\nCheckpoints unchanged: {sizes_before == sizes_after}")
    print(f"Profile written: {VISION / 'inference_profiles' / 'precision_v1.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
