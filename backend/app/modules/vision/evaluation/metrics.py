"""Detection / OCR / matching metrics — Phase 7C.

Metrics are only meaningful when labelled ground truth is supplied.
Never fabricate detections or claim accuracy without labelled data.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any


def iou_box(a: list[float], b: list[float]) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union else 0.0


def image_id_of(row: dict[str, Any]) -> str | None:
    """Canonical image identity for detection matching (Phase 8J)."""
    for key in ("image_id", "image", "filename", "file", "path"):
        val = row.get(key)
        if val is not None and str(val).strip() != "":
            return str(val)
    return None


def _same_image(pred: dict[str, Any], gt: dict[str, Any], *, enforce: bool) -> bool:
    """When enforce=True, require matching image_id when either side has one."""
    if not enforce:
        return True
    pk, gk = image_id_of(pred), image_id_of(gt)
    if pk is None and gk is None:
        return True
    if pk is None or gk is None:
        return False
    return pk == gk


def _should_enforce_image_id(
    predictions: list[dict[str, Any]], ground_truth: list[dict[str, Any]]
) -> bool:
    """Enforce when any row carries an image id (dataset eval). Synthetic fixtures omit ids."""
    return any(image_id_of(p) is not None for p in predictions) or any(
        image_id_of(g) is not None for g in ground_truth
    )


def _match_predictions(
    predictions: list[dict[str, Any]],
    ground_truth: list[dict[str, Any]],
    *,
    iou_threshold: float,
) -> tuple[int, int, int, dict[str, dict[str, int]], dict[str, dict[str, int]]]:
    matched_gt: set[int] = set()
    tp = fp = 0
    per_class: dict[str, dict[str, int]] = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    confusion: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    enforce = _should_enforce_image_id(predictions, ground_truth)

    for pred in sorted(predictions, key=lambda p: p.get("confidence", 0), reverse=True):
        best_iou = 0.0
        best_idx = -1
        for idx, gt in enumerate(ground_truth):
            if idx in matched_gt:
                continue
            if pred.get("class") != gt.get("class"):
                continue
            if not _same_image(pred, gt, enforce=enforce):
                continue
            score = iou_box(pred["box"], gt["box"])
            if score > best_iou:
                best_iou = score
                best_idx = idx
        cls = str(pred.get("class"))
        if best_idx >= 0 and best_iou >= iou_threshold:
            matched_gt.add(best_idx)
            tp += 1
            per_class[cls]["tp"] += 1
            confusion[cls][cls] += 1
        else:
            fp += 1
            per_class[cls]["fp"] += 1
            confusion[cls]["__background__"] += 1

    fn = 0
    for idx, gt in enumerate(ground_truth):
        if idx not in matched_gt:
            fn += 1
            per_class[str(gt.get("class"))]["fn"] += 1
    return tp, fp, fn, dict(per_class), {k: dict(v) for k, v in confusion.items()}


def _average_precision_for_class(
    predictions: list[dict[str, Any]],
    ground_truth: list[dict[str, Any]],
    *,
    class_name: str,
    iou_threshold: float,
) -> float | None:
    """VOC-style AP for one class at a fixed IoU threshold."""
    gts = [g for g in ground_truth if g.get("class") == class_name]
    preds = sorted(
        [p for p in predictions if p.get("class") == class_name],
        key=lambda p: p.get("confidence", 0),
        reverse=True,
    )
    if not gts:
        return None if not preds else 0.0
    matched: set[int] = set()
    tps: list[int] = []
    fps: list[int] = []
    enforce = _should_enforce_image_id(predictions, ground_truth)
    for pred in preds:
        best_iou = 0.0
        best_idx = -1
        for idx, gt in enumerate(gts):
            if idx in matched:
                continue
            if not _same_image(pred, gt, enforce=enforce):
                continue
            score = iou_box(pred["box"], gt["box"])
            if score > best_iou:
                best_iou = score
                best_idx = idx
        if best_idx >= 0 and best_iou >= iou_threshold:
            matched.add(best_idx)
            tps.append(1)
            fps.append(0)
        else:
            tps.append(0)
            fps.append(1)
    if not tps:
        return 0.0
    cum_tp = cum_fp = 0
    recalls: list[float] = []
    precisions: list[float] = []
    n_gt = len(gts)
    for tp_i, fp_i in zip(tps, fps):
        cum_tp += tp_i
        cum_fp += fp_i
        recalls.append(cum_tp / n_gt)
        precisions.append(cum_tp / (cum_tp + cum_fp))
    # 11-point interpolated AP
    ap = 0.0
    for t in [i / 10 for i in range(11)]:
        candidates = [p for r, p in zip(recalls, precisions) if r >= t]
        ap += max(candidates) if candidates else 0.0
    return ap / 11.0


def mean_average_precision(
    predictions: list[dict[str, Any]],
    ground_truth: list[dict[str, Any]],
    *,
    iou_threshold: float = 0.5,
) -> float | None:
    classes = sorted({str(g.get("class")) for g in ground_truth})
    if not classes:
        return None
    aps = []
    for cls in classes:
        ap = _average_precision_for_class(
            predictions, ground_truth, class_name=cls, iou_threshold=iou_threshold
        )
        if ap is not None:
            aps.append(ap)
    return sum(aps) / len(aps) if aps else None


def mean_average_precision_coco(
    predictions: list[dict[str, Any]],
    ground_truth: list[dict[str, Any]],
) -> float | None:
    """mAP@50:95 — mean of AP over IoU 0.50..0.95 step 0.05."""
    if not ground_truth:
        return None
    thresholds = [round(0.5 + i * 0.05, 2) for i in range(10)]
    values = [
        mean_average_precision(predictions, ground_truth, iou_threshold=t) for t in thresholds
    ]
    usable = [v for v in values if v is not None]
    return sum(usable) / len(usable) if usable else None


def evaluate_detections(
    predictions: list[dict[str, Any]],
    ground_truth: list[dict[str, Any]],
    *,
    iou_threshold: float = 0.5,
    model_version: str | None = None,
    dataset_version: str | None = None,
) -> dict[str, Any]:
    if not ground_truth:
        return {
            "precision": None,
            "recall": None,
            "f1": None,
            "mAP50": None,
            "mAP50_95": None,
            "per_class": {},
            "confusion_matrix": {},
            "sample_size": 0,
            "note": "No labelled ground truth provided — metrics not claimed.",
            "model_version": model_version,
            "dataset_version": dataset_version,
            "evaluation_date": datetime.now(timezone.utc).isoformat(),
            "weights_available": False,
        }

    tp, fp, fn, per_class, confusion = _match_predictions(
        predictions, ground_truth, iou_threshold=iou_threshold
    )
    precision = tp / (tp + fp) if (tp + fp) else None
    recall = tp / (tp + fn) if (tp + fn) else None
    f1 = None
    if precision is not None and recall is not None and (precision + recall) > 0:
        f1 = 2 * precision * recall / (precision + recall)

    enforce = _should_enforce_image_id(predictions, ground_truth)
    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "mAP50": mean_average_precision(predictions, ground_truth, iou_threshold=0.5),
        "mAP50_95": mean_average_precision_coco(predictions, ground_truth),
        "per_class": per_class,
        "confusion_matrix": confusion,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "sample_size": len(ground_truth),
        "iou_threshold": iou_threshold,
        "image_id_enforced": enforce,
        "model_version": model_version,
        "dataset_version": dataset_version,
        "evaluation_date": datetime.now(timezone.utc).isoformat(),
        "note": (
            "Metrics computed on supplied labelled samples only — not a production accuracy claim. "
            "When image_id is present on preds/GT, matches require the same image (Phase 8J)."
        ),
        "fixture_kind": "labelled",
        "definitions": {
            "precision": "TP / (TP + FP); TP = same-image same-class IoU≥thr match (greedy by confidence).",
            "recall": "TP / (TP + FN); FN = unmatched GT boxes.",
            "usable_coverage": (
                "When using accepted-tier preds only, usable_coverage = TP / |GT| = recall "
                "(same denominators)."
            ),
        },
    }


def confidence_calibration(
    predictions: list[dict[str, Any]],
    ground_truth: list[dict[str, Any]],
    *,
    iou_threshold: float = 0.5,
    bins: int = 5,
) -> dict[str, Any]:
    """Reliability diagram style bins: mean confidence vs empirical accuracy."""
    if not predictions or not ground_truth:
        return {
            "bins": [],
            "note": "Insufficient labelled pairs for calibration.",
            "false_positives": 0,
        }
    matched_gt: set[int] = set()
    rows: list[tuple[float, bool]] = []
    enforce = _should_enforce_image_id(predictions, ground_truth)
    for pred in sorted(predictions, key=lambda p: p.get("confidence", 0), reverse=True):
        conf = float(pred.get("confidence") or 0.0)
        best_iou = 0.0
        best_idx = -1
        for idx, gt in enumerate(ground_truth):
            if idx in matched_gt:
                continue
            if pred.get("class") != gt.get("class"):
                continue
            if not _same_image(pred, gt, enforce=enforce):
                continue
            score = iou_box(pred["box"], gt["box"])
            if score > best_iou:
                best_iou = score
                best_idx = idx
        correct = best_idx >= 0 and best_iou >= iou_threshold
        if correct:
            matched_gt.add(best_idx)
        rows.append((conf, correct))

    bin_stats = []
    for i in range(bins):
        lo, hi = i / bins, (i + 1) / bins
        group = [r for r in rows if (lo <= r[0] < hi) or (i == bins - 1 and r[0] == 1.0)]
        if not group:
            continue
        mean_conf = sum(c for c, _ in group) / len(group)
        accuracy = sum(1 for _, ok in group if ok) / len(group)
        bin_stats.append(
            {
                "range": [lo, hi],
                "count": len(group),
                "mean_confidence": mean_conf,
                "empirical_accuracy": accuracy,
                "gap": abs(mean_conf - accuracy),
            }
        )
    fp = sum(1 for _, ok in rows if not ok)
    return {
        "bins": bin_stats,
        "false_positives": fp,
        "predictions": len(rows),
        "note": "Calibration on labelled fixture only.",
    }


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        curr = [i]
        for j, cb in enumerate(b, start=1):
            ins, delete, sub = curr[j - 1] + 1, prev[j] + 1, prev[j - 1] + (ca != cb)
            curr.append(min(ins, delete, sub))
        prev = curr
    return prev[-1]


def evaluate_ocr(
    predictions: list[str],
    ground_truth: list[str],
    *,
    model_version: str | None = None,
    dataset_version: str | None = None,
) -> dict[str, Any]:
    if not ground_truth:
        return {
            "character_error_rate": None,
            "word_error_rate": None,
            "exact_marking_match_rate": None,
            "sample_size": 0,
            "note": "No OCR ground truth — metrics not claimed.",
            "model_version": model_version,
            "dataset_version": dataset_version,
            "evaluation_date": datetime.now(timezone.utc).isoformat(),
        }
    n = min(len(predictions), len(ground_truth))
    char_errors = char_total = 0
    word_errors = 0
    exact = 0
    for i in range(n):
        pred = predictions[i] or ""
        gt = ground_truth[i] or ""
        char_errors += levenshtein(pred, gt)
        char_total += max(len(gt), 1)
        word_errors += 0 if pred.split() == gt.split() else 1
        exact += 1 if pred == gt else 0
    return {
        "character_error_rate": char_errors / char_total if char_total else None,
        "word_error_rate": word_errors / n if n else None,
        "exact_marking_match_rate": exact / n if n else None,
        "sample_size": n,
        "model_version": model_version,
        "dataset_version": dataset_version,
        "evaluation_date": datetime.now(timezone.utc).isoformat(),
        "fixture_kind": "labelled",
        "note": "OCR metrics on labelled pairs only.",
    }


def evaluate_component_matching(
    predictions: list[dict[str, Any]],
    ground_truth: list[dict[str, Any]],
) -> dict[str, Any]:
    """Evaluate identification candidates against labelled part numbers.

    Each item: {detection_id, predicted_part, expected_part, match_source?}
    """
    if not ground_truth:
        return {
            "top1_accuracy": None,
            "sample_size": 0,
            "note": "No matching ground truth — metrics not claimed.",
        }
    correct = 0
    for row in ground_truth:
        expected = (row.get("expected_part") or "").strip().upper()
        predicted = (row.get("predicted_part") or "").strip().upper()
        if expected and predicted and expected == predicted:
            correct += 1
    n = len(ground_truth)
    return {
        "top1_accuracy": correct / n if n else None,
        "correct": correct,
        "sample_size": n,
        "fixture_kind": "labelled_synthetic" if any(r.get("synthetic") for r in ground_truth) else "labelled",
        "note": "Matching accuracy on labelled pairs only; separate from detection/OCR.",
        "evaluation_date": datetime.now(timezone.utc).isoformat(),
    }
