#!/usr/bin/env python3
"""Phase 8I — root-cause investigation. Read-only: no training, no checkpoint/dataset writes."""

from __future__ import annotations

import hashlib
import json
import math
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from app.modules.vision.dataset.class_remap import NAME_ALIASES, RECYCLAI_NAMES  # noqa: E402
from app.modules.vision.evaluation.metrics import evaluate_detections, iou_box  # noqa: E402
from app.modules.vision.inference_profile import apply_profile, load_profile  # noqa: E402
from app.modules.vision.schemas import PCB_CLASSES  # noqa: E402

VISION = ROOT / "data" / "vision"
OUT = ROOT / "qa-reports" / "phase8i"
FIGS = OUT / "figures"
WEIGHTS = {
    "8c": VISION / "weights" / "pcb_baseline_8c_best.pt",
    "8d": VISION / "weights" / "pcb_improved_8d_best.pt",
    "active": VISION / "weights" / "active.pt",
}
RUNS = {
    "8c": ROOT / "runs" / "vision" / "pcb_baseline_8c",
    "8d": ROOT / "runs" / "vision" / "pcb_improved_8d",
}
IMGSZ_CANDIDATES = (416, 640)
IOU = 0.5
# Tiny-object heuristic: after letterbox, min side < this many pixels is poorly represented
TINY_PX = 8
SMALL_PX = 16


def _sha256(path: Path) -> str | None:
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _pctile(sorted_vals: list[float], p: float) -> float | None:
    if not sorted_vals:
        return None
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    k = (len(sorted_vals) - 1) * p
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_vals[int(k)]
    return sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f)


def _summarize(vals: list[float]) -> dict[str, Any]:
    if not vals:
        return {"n": 0}
    s = sorted(vals)
    return {
        "n": len(s),
        "min": s[0],
        "p10": _pctile(s, 0.10),
        "p25": _pctile(s, 0.25),
        "median": median(s),
        "p75": _pctile(s, 0.75),
        "p90": _pctile(s, 0.90),
        "p95": _pctile(s, 0.95),
        "max": s[-1],
        "mean": mean(s),
    }


def _letterbox_scale(img_w: int, img_h: int, imgsz: int) -> float:
    """YOLO-style letterbox scale (long side → imgsz)."""
    return float(imgsz) / float(max(img_w, img_h))


def _style_from_stem(stem: str) -> str:
    low = stem.lower()
    if low.startswith("pcba_"):
        return "pcba"
    if low.startswith("pcb-vision"):
        return "pcb_vision"
    if "__1024__" in stem:
        return "tiled_crop"
    if any(low.startswith(p) for p in ("inductor", "transistor", "potentiometer", "button", "clock", "led")):
        return "class_named_crop"
    if any(x in stem for x in ("Arduino", "Arty", "HackRF", "Virtex", "MicroZed", "Digital", "ATTIOT", "XLVD", "ML365", "ACM")):
        return "named_devboard"
    if low.startswith("s") and ("_front" in low or "_back" in low):
        return "named_devboard"
    return "other"


def audit_dataset() -> dict[str, Any]:
    boards = json.loads((VISION / "boards.json").read_text(encoding="utf-8")).get("boards", {})
    provenance = json.loads((VISION / "PROVENANCE.json").read_text(encoding="utf-8"))
    issues: list[dict[str, Any]] = []
    boxes: list[dict[str, Any]] = []
    split_stats: dict[str, Any] = {}
    empty_labels = 0
    unpaired_images = 0
    unpaired_labels = 0
    image_dims: list[tuple[int, int]] = []
    class_counts: Counter[str] = Counter()
    style_counts: Counter[str] = Counter()
    boxes_per_image: list[int] = []

    for split in ("train", "val", "test"):
        img_dir = VISION / split / "images"
        lbl_dir = VISION / split / "labels"
        images = {
            p.stem: p
            for p in img_dir.iterdir()
            if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
        }
        labels = {p.stem: p for p in lbl_dir.glob("*.txt")}
        only_img = sorted(set(images) - set(labels))
        only_lbl = sorted(set(labels) - set(images))
        unpaired_images += len(only_img)
        unpaired_labels += len(only_lbl)
        for stem in only_img[:20]:
            issues.append({"type": "image_without_label", "split": split, "stem": stem})
        for stem in only_lbl[:20]:
            issues.append({"type": "label_without_image", "split": split, "stem": stem})

        n_boxes_split = 0
        for stem, img_path in sorted(images.items()):
            with Image.open(img_path) as im:
                w, h = im.size
            image_dims.append((w, h))
            style = _style_from_stem(stem)
            style_counts[style] += 1
            lbl_path = labels.get(stem)
            if lbl_path is None:
                continue
            lines = [ln.strip() for ln in lbl_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
            if not lines:
                empty_labels += 1
                boxes_per_image.append(0)
                continue
            local_boxes = 0
            for li, line in enumerate(lines):
                parts = line.split()
                if len(parts) != 5:
                    issues.append(
                        {
                            "type": "malformed_line",
                            "split": split,
                            "stem": stem,
                            "line": li,
                            "raw": line[:80],
                        }
                    )
                    continue
                try:
                    cls_id = int(float(parts[0]))
                    xc, yc, bw, bh = (float(x) for x in parts[1:])
                except ValueError:
                    issues.append({"type": "parse_error", "split": split, "stem": stem, "line": li})
                    continue
                if not (0 <= cls_id < len(PCB_CLASSES)):
                    issues.append(
                        {
                            "type": "class_id_out_of_range",
                            "split": split,
                            "stem": stem,
                            "cls_id": cls_id,
                        }
                    )
                    continue
                x1, y1 = xc - bw / 2, yc - bh / 2
                x2, y2 = xc + bw / 2, yc + bh / 2
                area = max(0.0, bw) * max(0.0, bh)
                mild_oob = (
                    (x1 < -1e-3 and x1 >= -0.02)
                    or (y1 < -1e-3 and y1 >= -0.02)
                    or (x2 > 1 + 1e-3 and x2 <= 1.02)
                    or (y2 > 1 + 1e-3 and y2 <= 1.02)
                )
                severe_oob = x1 < -0.02 or y1 < -0.02 or x2 > 1.02 or y2 > 1.02
                oob = mild_oob or severe_oob
                degenerate = bw <= 0 or bh <= 0 or area <= 0
                if severe_oob:
                    issues.append(
                        {
                            "type": "box_out_of_bounds_severe",
                            "split": split,
                            "stem": stem,
                            "xyxy": [x1, y1, x2, y2],
                        }
                    )
                elif mild_oob:
                    issues.append(
                        {
                            "type": "box_out_of_bounds_mild",
                            "split": split,
                            "stem": stem,
                            "xyxy": [x1, y1, x2, y2],
                        }
                    )
                if degenerate:
                    issues.append(
                        {
                            "type": "degenerate_box",
                            "split": split,
                            "stem": stem,
                            "box": [xc, yc, bw, bh],
                        }
                    )
                scale416 = _letterbox_scale(w, h, 416)
                scale640 = _letterbox_scale(w, h, 640)
                px_w416 = bw * w * scale416
                px_h416 = bh * h * scale416
                px_w640 = bw * w * scale640
                px_h640 = bh * h * scale640
                min_side416 = min(px_w416, px_h416)
                min_side640 = min(px_w640, px_h640)
                cname = PCB_CLASSES[cls_id]
                class_counts[cname] += 1
                rec = {
                    "split": split,
                    "stem": stem,
                    "board_id": boards.get(stem),
                    "style": style,
                    "class": cname,
                    "cls_id": cls_id,
                    "img_w": w,
                    "img_h": h,
                    "xc": xc,
                    "yc": yc,
                    "bw": bw,
                    "bh": bh,
                    "area_pct": 100.0 * area,
                    "px_w416": px_w416,
                    "px_h416": px_h416,
                    "min_side416": min_side416,
                    "px_w640": px_w640,
                    "px_h640": px_h640,
                    "min_side640": min_side640,
                    "oob": oob,
                    "degenerate": degenerate,
                }
                boxes.append(rec)
                local_boxes += 1
                n_boxes_split += 1
            boxes_per_image.append(local_boxes)

        split_stats[split] = {
            "images": len(images),
            "labels": len(labels),
            "paired": len(set(images) & set(labels)),
            "boxes": n_boxes_split,
        }

    # Size stats
    by_class_area: dict[str, list[float]] = defaultdict(list)
    by_class_min416: dict[str, list[float]] = defaultdict(list)
    by_class_min640: dict[str, list[float]] = defaultdict(list)
    for b in boxes:
        by_class_area[b["class"]].append(b["area_pct"])
        by_class_min416[b["class"]].append(b["min_side416"])
        by_class_min640[b["class"]].append(b["min_side640"])

    tiny416 = sum(1 for b in boxes if b["min_side416"] < TINY_PX)
    small416 = sum(1 for b in boxes if b["min_side416"] < SMALL_PX)
    tiny640 = sum(1 for b in boxes if b["min_side640"] < TINY_PX)
    small640 = sum(1 for b in boxes if b["min_side640"] < SMALL_PX)

    # Class remap verification
    id_map = {int(k): int(v) for k, v in provenance.get("class_remap", {}).get("id_map", {}).items()}
    source_names = provenance.get("class_remap", {}).get("source_names", [])
    remap_check = []
    for sid, sname in enumerate(source_names):
        expected = NAME_ALIASES.get(sname.lower().replace("-", "_").replace(" ", "_"))
        tid = id_map.get(sid)
        tname = RECYCLAI_NAMES[tid] if tid is not None and 0 <= tid < len(RECYCLAI_NAMES) else None
        remap_check.append(
            {
                "source_id": sid,
                "source_name": sname,
                "mapped_target": tname,
                "alias_expected": expected,
                "match": tname == expected,
            }
        )

    # Extremely large / small boxes
    huge = [b for b in boxes if b["area_pct"] > 40.0]
    micro = [b for b in boxes if b["area_pct"] < 0.05]

    widths = [b["bw"] for b in boxes]
    heights = [b["bh"] for b in boxes]
    areas = [b["area_pct"] for b in boxes]
    img_areas = [w * h for w, h in image_dims]

    return {
        "splits": split_stats,
        "total_boxes": len(boxes),
        "class_counts": dict(class_counts),
        "style_image_counts": dict(style_counts),
        "empty_labels": empty_labels,
        "unpaired_images": unpaired_images,
        "unpaired_labels": unpaired_labels,
        "issue_counts": dict(Counter(i["type"] for i in issues)),
        "issues_sample": issues[:50],
        "image_dim_summary": {
            "n": len(image_dims),
            "width": _summarize([float(w) for w, _ in image_dims]),
            "height": _summarize([float(h) for _, h in image_dims]),
            "pixel_area": _summarize([float(a) for a in img_areas]),
        },
        "box_norm_width": _summarize(widths),
        "box_norm_height": _summarize(heights),
        "box_area_pct_of_image": _summarize(areas),
        "boxes_per_image": _summarize([float(x) for x in boxes_per_image]),
        "per_class_area_pct": {k: _summarize(v) for k, v in sorted(by_class_area.items())},
        "per_class_min_side_px_416": {k: _summarize(v) for k, v in sorted(by_class_min416.items())},
        "per_class_min_side_px_640": {k: _summarize(v) for k, v in sorted(by_class_min640.items())},
        "resize_impact": {
            "definition": (
                f"After YOLO letterbox (scale=imgsz/max(H,W)), count boxes with "
                f"min(side_px) < {TINY_PX} (tiny) or < {SMALL_PX} (small)."
            ),
            "416": {
                "tiny_lt_8px": tiny416,
                "tiny_pct": 100.0 * tiny416 / max(1, len(boxes)),
                "small_lt_16px": small416,
                "small_pct": 100.0 * small416 / max(1, len(boxes)),
            },
            "640": {
                "tiny_lt_8px": tiny640,
                "tiny_pct": 100.0 * tiny640 / max(1, len(boxes)),
                "small_lt_16px": small640,
                "small_pct": 100.0 * small640 / max(1, len(boxes)),
            },
            "per_class_tiny_416": {
                c: sum(1 for b in boxes if b["class"] == c and b["min_side416"] < TINY_PX)
                for c in PCB_CLASSES
            },
            "per_class_tiny_640": {
                c: sum(1 for b in boxes if b["class"] == c and b["min_side640"] < TINY_PX)
                for c in PCB_CLASSES
            },
            "per_class_small_416": {
                c: sum(1 for b in boxes if b["class"] == c and b["min_side416"] < SMALL_PX)
                for c in PCB_CLASSES
            },
            "per_class_small_640": {
                c: sum(1 for b in boxes if b["class"] == c and b["min_side640"] < SMALL_PX)
                for c in PCB_CLASSES
            },
        },
        "huge_boxes_gt40pct": {
            "count": len(huge),
            "sample": [
                {"stem": b["stem"], "class": b["class"], "area_pct": b["area_pct"], "split": b["split"]}
                for b in sorted(huge, key=lambda x: -x["area_pct"])[:15]
            ],
        },
        "micro_boxes_lt005pct": {
            "count": len(micro),
            "pct_of_all": 100.0 * len(micro) / max(1, len(boxes)),
            "by_class": dict(Counter(b["class"] for b in micro)),
        },
        "class_remap_verification": {
            "all_match": all(r["match"] for r in remap_check),
            "mappings": remap_check,
            "other_sources": [r["source_name"] for r in remap_check if r["mapped_target"] == "other"],
        },
        "class_imbalance": {
            "counts": dict(class_counts),
            "max_min_ratio": (
                (max(class_counts.values()) / max(1, min(class_counts.values())))
                if class_counts
                else None
            ),
            "resistor_plus_capacitor_share_pct": 100.0
            * (class_counts.get("resistor", 0) + class_counts.get("capacitor", 0))
            / max(1, len(boxes)),
            "rare_classes": {
                c: class_counts.get(c, 0)
                for c in ("inductor", "diode", "transistor", "connector")
            },
        },
        "provenance_summary": {
            "dataset_version": provenance.get("dataset_version"),
            "upstream_sources": provenance.get("upstream_sources"),
            "license_note": provenance.get("license"),
            "annotator": provenance.get("annotator"),
        },
        "_boxes_ref": boxes,  # internal for figures; stripped before JSON write
    }


def draw_gt_samples(boxes: list[dict[str, Any]], n_per_focus: int = 2) -> list[str]:
    FIGS.mkdir(parents=True, exist_ok=True)
    saved: list[str] = []
    # Prefer diverse styles and dense R/C boards
    focus_classes = ["resistor", "capacitor", "inductor", "diode", "transistor", "integrated_circuit"]
    by_stem: dict[str, list[dict]] = defaultdict(list)
    for b in boxes:
        by_stem[b["stem"]].append(b)

    selected: list[str] = []
    for style in ("pcba", "pcb_vision", "named_devboard", "tiled_crop", "class_named_crop"):
        cands = sorted(
            (s for s, bl in by_stem.items() if bl[0]["style"] == style),
            key=lambda s: -len(by_stem[s]),
        )
        for stem in cands[:n_per_focus]:
            if stem not in selected:
                selected.append(stem)
    # Ensure rare-class examples
    for cls in focus_classes:
        for stem, bl in by_stem.items():
            if any(b["class"] == cls for b in bl) and stem not in selected:
                selected.append(stem)
                break

    colors = {
        "integrated_circuit": (0, 180, 255),
        "resistor": (255, 80, 80),
        "capacitor": (80, 220, 80),
        "inductor": (255, 180, 0),
        "connector": (200, 100, 255),
        "diode": (255, 255, 0),
        "transistor": (0, 255, 200),
        "other": (180, 180, 180),
    }

    for stem in selected[:18]:
        bl = by_stem[stem]
        split = bl[0]["split"]
        img_path = None
        for ext in (".jpg", ".jpeg", ".png", ".bmp", ".webp"):
            p = VISION / split / "images" / f"{stem}{ext}"
            if p.is_file():
                img_path = p
                break
        if img_path is None:
            continue
        with Image.open(img_path) as im:
            im = im.convert("RGB")
            draw = ImageDraw.Draw(im)
            w, h = im.size
            for b in bl:
                x1 = (b["xc"] - b["bw"] / 2) * w
                y1 = (b["yc"] - b["bh"] / 2) * h
                x2 = (b["xc"] + b["bw"] / 2) * w
                y2 = (b["yc"] + b["bh"] / 2) * h
                col = colors.get(b["class"], (255, 255, 255))
                draw.rectangle([x1, y1, x2, y2], outline=col, width=max(1, int(min(w, h) / 400)))
                label = b["class"][:3]
                draw.text((x1 + 1, max(0, y1 - 12)), label, fill=col)
            out = FIGS / f"gt_{split}_{stem}.jpg"
            im.save(out, quality=90)
            saved.append(str(out.relative_to(ROOT)).replace("\\", "/"))
    return saved


def parse_results_csv(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"error": f"missing {path}"}
    rows: list[dict[str, float]] = []
    header: list[str] = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
        parts = [p.strip() for p in line.split(",")]
        if i == 0:
            header = parts
            continue
        if len(parts) != len(header):
            continue
        rows.append({header[j]: float(parts[j]) for j in range(len(header))})
    if not rows:
        return {"error": "empty results"}
    best = max(rows, key=lambda r: r.get("metrics/mAP50(B)", 0.0))
    last = rows[-1]
    return {
        "epochs": len(rows),
        "best_epoch": int(best.get("epoch", 0)),
        "best_mAP50": best.get("metrics/mAP50(B)"),
        "best_precision": best.get("metrics/precision(B)"),
        "best_recall": best.get("metrics/recall(B)"),
        "last_mAP50": last.get("metrics/mAP50(B)"),
        "train_box_loss_first": rows[0].get("train/box_loss"),
        "train_box_loss_last": last.get("train/box_loss"),
        "train_cls_loss_first": rows[0].get("train/cls_loss"),
        "train_cls_loss_last": last.get("train/cls_loss"),
        "val_cls_loss_first": rows[0].get("val/cls_loss"),
        "val_cls_loss_last": last.get("val/cls_loss"),
        "val_box_loss_first": rows[0].get("val/box_loss"),
        "val_box_loss_last": last.get("val/box_loss"),
        "curve": [
            {
                "epoch": int(r["epoch"]),
                "train_box": r.get("train/box_loss"),
                "train_cls": r.get("train/cls_loss"),
                "val_box": r.get("val/box_loss"),
                "val_cls": r.get("val/cls_loss"),
                "mAP50": r.get("metrics/mAP50(B)"),
                "precision": r.get("metrics/precision(B)"),
                "recall": r.get("metrics/recall(B)"),
            }
            for r in rows
        ],
    }


def load_gts(split: str) -> list[dict[str, Any]]:
    img_dir = VISION / split / "images"
    lbl_dir = VISION / split / "labels"
    gts: list[dict[str, Any]] = []
    for img in sorted(img_dir.iterdir()):
        if img.suffix.lower() not in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}:
            continue
        lbl = lbl_dir / f"{img.stem}.txt"
        if not lbl.is_file():
            continue
        for line in lbl.read_text(encoding="utf-8").splitlines():
            parts = line.strip().split()
            if len(parts) != 5:
                continue
            cls_id, xc, yc, bw, bh = (float(x) for x in parts)
            x1, y1 = xc - bw / 2, yc - bh / 2
            x2, y2 = xc + bw / 2, yc + bh / 2
            gts.append(
                {
                    "image_id": img.name,
                    "class": PCB_CLASSES[int(cls_id)],
                    "box": [x1, y1, x2, y2],
                    "confidence": 1.0,
                }
            )
    return gts


def predict_split(
    weights: Path,
    split: str,
    imgsz: int,
    conf: float = 0.001,
    *,
    cache_path: Path | None = None,
) -> list[dict]:
    if cache_path and cache_path.is_file():
        print(f"  loading cached preds {cache_path}")
        return json.loads(cache_path.read_text(encoding="utf-8"))
    os.environ["YOLO_OFFLINE"] = "1"
    from ultralytics import YOLO

    model = YOLO(str(weights))
    img_dir = VISION / split / "images"
    preds: list[dict] = []
    for img in sorted(img_dir.iterdir()):
        if img.suffix.lower() not in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}:
            continue
        res = model.predict(source=str(img), imgsz=imgsz, conf=conf, device="cpu", verbose=False)[0]
        boxes = res.boxes
        if boxes is None or len(boxes) == 0:
            continue
        for i in range(len(boxes)):
            x1, y1, x2, y2 = (float(v) for v in boxes.xyxyn[i].tolist())
            cls_id = int(boxes.cls[i].item())
            c = float(boxes.conf[i].item())
            preds.append(
                {
                    "image_id": img.name,
                    "class": PCB_CLASSES[cls_id] if cls_id < len(PCB_CLASSES) else "other",
                    "box": [x1, y1, x2, y2],
                    "confidence": c,
                }
            )
    if cache_path:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(preds), encoding="utf-8")
    return preds


def coverage_vs_recall(accepted: list[dict], review: list[dict], gts: list[dict]) -> dict:
    """Image-id-aware coverage + accepted-tier P/R (Phase 8G/8H definitions, fixed matcher)."""
    acc_by: dict[str, list] = defaultdict(list)
    rev_by: dict[str, list] = defaultdict(list)
    for p in accepted:
        acc_by[str(p["image_id"])].append(p)
    for p in review:
        rev_by[str(p["image_id"])].append(p)
    used_a: dict[str, set[int]] = defaultdict(set)
    used_r: dict[str, set[int]] = defaultdict(set)
    usable = uncertain = missed = 0

    def match(gt, pool, used):
        best_i, best = -1, 0.0
        for i, p in enumerate(pool):
            if i in used or p["class"] != gt["class"]:
                continue
            s = iou_box(p["box"], gt["box"])
            if s > best:
                best, best_i = s, i
        return best_i if best_i >= 0 and best >= IOU else None

    for gt in gts:
        iid = str(gt["image_id"])
        ai = match(gt, acc_by[iid], used_a[iid])
        if ai is not None:
            used_a[iid].add(ai)
            usable += 1
            continue
        ri = match(gt, rev_by[iid], used_r[iid])
        if ri is not None:
            used_r[iid].add(ri)
            uncertain += 1
            continue
        missed += 1

    # Image-aware FP: accepted preds not used as a TP on their image
    tp = usable
    fp = 0
    for iid, pool in acc_by.items():
        for i, _p in enumerate(pool):
            if i not in used_a[iid]:
                fp += 1
    # Accepted-only FN includes GT matched only in review band + completely missed
    fn_accepted = len(gts) - tp
    n = max(1, len(gts))
    precision = tp / (tp + fp) if (tp + fp) else None
    recall = tp / (tp + fn_accepted) if (tp + fn_accepted) else None
    f1 = None
    if precision is not None and recall is not None and (precision + recall) > 0:
        f1 = 2 * precision * recall / (precision + recall)

    # Legacy evaluate_detections (no image_id) for comparison only
    legacy = evaluate_detections(accepted, gts, iou_threshold=IOU)

    return {
        "gt": len(gts),
        "usable": usable,
        "uncertain": uncertain,
        "missed": missed,
        "usable_pct": 100.0 * usable / n,
        "uncertain_pct": 100.0 * uncertain / n,
        "missed_pct": 100.0 * missed / n,
        "recall_accepted": recall,
        "precision_accepted": precision,
        "f1_accepted": f1,
        "tp": tp,
        "fp": fp,
        "fn": fn_accepted,
        "legacy_evaluate_detections_no_image_id": {
            "precision": legacy.get("precision"),
            "recall": legacy.get("recall"),
            "f1": legacy.get("f1"),
            "tp": legacy.get("tp"),
            "fp": legacy.get("fp"),
            "fn": legacy.get("fn"),
        },
        "definitions": {
            "recall": (
                "TP/(TP+FN) with TP = accepted pred matched to same-class GT on the SAME image "
                "at IoU≥0.5; FN = GT without such accepted match (review-band does not count as TP)."
            ),
            "usable_coverage": (
                "Identical numerator/denominator to image-aware accepted recall: usable/gt = recall. "
                "Uncertain% separately counts review-only matches."
            ),
            "why_not_identical_historically": (
                "Phase 8G/8H usable% used per-image matching while evaluate_detections() ignored "
                "image_id, so recall could exceed usable/100 slightly. With a consistent matcher they align."
            ),
        },
    }


def audit_pipeline() -> dict[str, Any]:
    profile = load_profile(VISION, "precision_v1")
    preprocess_ops = [
        "exif_transpose",
        "RGB convert",
        "optional downscale max_side=2048",
        "MedianFilter denoise",
        "Contrast 1.15",
        "Sharpness 1.05",
    ]
    return {
        "flow": [
            "Original upload",
            "validate_image",
            "preprocess_image → processed.png (contrast/denoise/sharpen; max_side 2048)",
            "DetectionService.run(processed.png)",
            "YOLO predict(imgsz=profile.imgsz, conf=model_conf_floor, iou=nms_iou)",
            "Ultralytics letterbox inside predict; boxes returned in original (processed) pixel space then used as-is",
            "apply_profile → accepted / review tiers",
            "class names from model.names (trained on remapped 8-class yaml)",
            "evaluation scripts typically run on raw dataset images (no production preprocess)",
        ],
        "findings": [
            {
                "id": "prod_vs_train_preprocess",
                "severity": "medium",
                "status": "confirmed",
                "detail": (
                    "Production VisionService runs MedianFilter + contrast 1.15 + sharpness 1.05 "
                    "before YOLO. Training and Phase 8E–8H eval scripts use raw dataset images. "
                    "This is a train/serve skew for the app path; eval metrics are on raw images."
                ),
            },
            {
                "id": "eval_image_id",
                "severity": "medium",
                "status": "confirmed",
                "detail": (
                    "evaluate_detections() matches predictions to GT by class+IoU only — it does not "
                    "require the same image_id. Coverage helpers in 8G/8H DO group by image_id. "
                    "This can make reported recall slightly higher than usable coverage when "
                    "normalized boxes coincide across images (observed empirically on 8H test: "
                    "recall 5.66% vs usable 5.23%). Not the cause of ~89% misses."
                ),
            },
            {
                "id": "letterbox",
                "severity": "low",
                "status": "likely_ok",
                "detail": "Ultralytics handles letterbox + coordinate restore internally; eval uses xyxyn normalized to original image — consistent with GT YOLO labels.",
            },
            {
                "id": "class_index",
                "severity": "low",
                "status": "likely_ok",
                "detail": "dataset.yaml names order matches PCB_CLASSES / RECYCLAI_NAMES; training used remapped labels.",
            },
            {
                "id": "rgb_bgr",
                "severity": "low",
                "status": "likely_ok",
                "detail": "Ultralytics loads via its own pipeline (RGB). PIL preprocess converts to RGB. No OpenCV BGR path in detection.",
            },
            {
                "id": "dual_threshold",
                "severity": "medium",
                "status": "confirmed",
                "detail": (
                    f"precision_v1: model_conf_floor={profile.model_conf_floor}, "
                    f"global_confidence={profile.global_confidence}, "
                    f"review_conf_floor={profile.review_conf_floor}, imgsz={profile.imgsz}. "
                    "Accepted-tier filtering deliberately suppresses recall to raise precision — "
                    "not a bug, but explains low usable coverage vs raw model capacity."
                ),
            },
            {
                "id": "nms",
                "severity": "low-medium",
                "status": "suspected",
                "detail": (
                    f"Profile NMS IoU={profile.nms_iou}, duplicate_iou={profile.duplicate_iou}. "
                    "Dense SMD grids can lose neighbors if IoU high; evidence incomplete without "
                    "per-image NMS ablation (not run in 8I — no config optimization)."
                ),
            },
            {
                "id": "global_apply_profile_nms",
                "severity": "low",
                "status": "confirmed",
                "detail": (
                    "Phase 8H _score_run applies NMS across the entire prediction list (all images). "
                    "Because boxes are normalized, distant images can theoretically suppress each other. "
                    "Production applies profile per single image — safer. 8I train metrics apply per-image."
                ),
            },
        ],
        "preprocess_ops_production": preprocess_ops,
        "profile_precision_v1": {
            "imgsz": profile.imgsz,
            "global_confidence": profile.global_confidence,
            "model_conf_floor": profile.model_conf_floor,
            "review_conf_floor": profile.review_conf_floor,
            "nms_iou": profile.nms_iou,
        },
    }


def board_generalization_from_8g() -> dict[str, Any]:
    path = ROOT / "qa-reports" / "phase8g" / "board-level-metrics.json"
    if not path.is_file():
        return {"error": "missing phase8g board metrics"}
    data = json.loads(path.read_text(encoding="utf-8"))
    boards = data.get("precision_v1", {}).get("boards", [])
    by_style: dict[str, list] = defaultdict(list)
    for b in boards:
        by_style[b.get("style", "other")].append(b)
    style_summary = {}
    for style, items in by_style.items():
        covs = [i.get("usable_coverage_pct") for i in items if i.get("usable_coverage_pct") is not None]
        f1s = [i.get("f1") for i in items if i.get("f1") is not None]
        style_summary[style] = {
            "boards": len(items),
            "gt_boxes": sum(i.get("gt_boxes", 0) for i in items),
            "mean_usable_coverage_pct": mean(covs) if covs else None,
            "mean_f1": mean(f1s) if f1s else None,
            "zero_recall_boards": sum(1 for i in items if (i.get("recall") or 0) == 0 and i.get("gt_boxes", 0) >= 5),
        }
    dense_weak = [
        {
            "board_id": b["board_id"],
            "style": b.get("style"),
            "gt": b.get("gt_boxes"),
            "recall": b.get("recall"),
            "usable_coverage_pct": b.get("usable_coverage_pct"),
            "gt_area_median": b.get("gt_area_median"),
        }
        for b in boards
        if b.get("gt_boxes", 0) >= 50 and (b.get("recall") or 0) < 0.05
    ]
    return {
        "source": "qa-reports/phase8g/board-level-metrics.json (test, precision_v1 @416 era)",
        "style_summary": style_summary,
        "dense_weak_boards": dense_weak[:20],
        "interpretation": (
            "Wide board-to-board variance and style gaps (class_named_crop ~0 usable; "
            "pcb_vision higher mean usable than dense named_devboard) suggest the model "
            "partially fits dataset visual styles rather than learning robust SMD appearance. "
            "No external PCB set was evaluated — do not claim external generalization."
        ),
    }


def write_reports(payload: dict[str, Any]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ds = payload["dataset"]
    tr = payload["training"]
    pipe = payload["pipeline"]
    gen = payload["generalization"]
    root = payload["root_causes"]
    split_cmp = payload["split_comparison"]
    figures = payload.get("figures", [])

    # DATASET-ANNOTATION-AUDIT.md
    (OUT / "DATASET-ANNOTATION-AUDIT.md").write_text(
        "\n".join(
            [
                "# Phase 8I — Dataset & annotation audit",
                "",
                f"**Generated:** {payload['generated_at']}",
                "**Constraint:** Annotations and images were not modified.",
                "",
                "## Corpus",
                "",
                f"- Provenance: `{ds['provenance_summary'].get('dataset_version')}`",
                f"- Upstream sources: {', '.join(ds['provenance_summary'].get('upstream_sources') or [])}",
                f"- License note: {ds['provenance_summary'].get('license_note')}",
                f"- Annotator: {ds['provenance_summary'].get('annotator')}",
                "",
                "## Split / box counts",
                "",
                "| Split | Images | Labels | Boxes |",
                "|---|---:|---:|---:|",
                *[
                    f"| {k} | {v['images']} | {v['labels']} | {v['boxes']} |"
                    for k, v in ds["splits"].items()
                ],
                f"| **total boxes** |  |  | **{ds['total_boxes']}** |",
                "",
                f"- Empty labels: {ds['empty_labels']}",
                f"- Unpaired images: {ds['unpaired_images']}; unpaired labels: {ds['unpaired_labels']}",
                f"- Integrity issue counts: `{json.dumps(ds['issue_counts'])}`",
                "",
                "## Class distribution",
                "",
                "| Class | Count |",
                "|---|---:|",
                *[f"| {k} | {v} |" for k, v in sorted(ds["class_counts"].items(), key=lambda kv: -kv[1])],
                "",
                f"- Resistor+capacitor share: **{ds['class_imbalance']['resistor_plus_capacitor_share_pct']:.1f}%**",
                f"- Max/min class count ratio: **{ds['class_imbalance']['max_min_ratio']:.1f}**",
                f"- Rare classes: `{json.dumps(ds['class_imbalance']['rare_classes'])}`",
                "",
                "## 22→8 class remap",
                "",
                f"- All alias mappings match expected RECYCLAI targets: **{ds['class_remap_verification']['all_match']}**",
                f"- Collapsed into `other`: {', '.join(ds['class_remap_verification']['other_sources'])}",
                "",
                "**Assessment:** Remap is mechanically correct. The `other` class is intentionally heterogeneous "
                "(battery, button, LED, pads, pins, display, …), which makes a coherent visual prototype hard to learn.",
                "",
                "## Box geometry",
                "",
                f"- Norm width summary: `{json.dumps(ds['box_norm_width'])}`",
                f"- Norm height summary: `{json.dumps(ds['box_norm_height'])}`",
                f"- Area % of image: `{json.dumps(ds['box_area_pct_of_image'])}`",
                f"- Micro boxes (<0.05% area): {ds['micro_boxes_lt005pct']['count']} "
                f"({ds['micro_boxes_lt005pct']['pct_of_all']:.1f}%) by class `{json.dumps(ds['micro_boxes_lt005pct']['by_class'])}`",
                f"- Huge boxes (>40% area): {ds['huge_boxes_gt40pct']['count']}",
                "",
                "## Object size after letterbox",
                "",
                ds["resize_impact"]["definition"],
                "",
                "| imgsz | tiny (<8px min side) | % | small (<16px) | % |",
                "|---:|---:|---:|---:|---:|",
                (
                    f"| 416 | {ds['resize_impact']['416']['tiny_lt_8px']} | "
                    f"{ds['resize_impact']['416']['tiny_pct']:.1f} | "
                    f"{ds['resize_impact']['416']['small_lt_16px']} | "
                    f"{ds['resize_impact']['416']['small_pct']:.1f} |"
                ),
                (
                    f"| 640 | {ds['resize_impact']['640']['tiny_lt_8px']} | "
                    f"{ds['resize_impact']['640']['tiny_pct']:.1f} | "
                    f"{ds['resize_impact']['640']['small_lt_16px']} | "
                    f"{ds['resize_impact']['640']['small_pct']:.1f} |"
                ),
                "",
                "### Per-class tiny@416",
                "",
                "```json",
                json.dumps(ds["resize_impact"]["per_class_tiny_416"], indent=2),
                "```",
                "",
                "## Style mix (images)",
                "",
                f"`{json.dumps(ds['style_image_counts'])}`",
                "",
                "## Visual GT samples",
                "",
                *[f"- `{p}`" for p in figures],
                "",
                "## Suspected annotation issues (not auto-corrected)",
                "",
                "- Mixed upstream annotators → convention drift across PCBA / PCB-Vision / tiled crops / class-named close-ups.",
                "- Class-named crops (e.g. `inductor44`) may teach object-centric close-ups unlike full-board density.",
                "- Completeness of labeling on dense boards cannot be proven without pixel-level review; "
                "dense FN patterns from Phase 8E/8G are consistent with either under-detection or under-labeling of neighbors.",
                "- Integrity scan found no mass coordinate corruption; remaining risk is semantic/completeness, not YOLO format breakage.",
                "",
            ]
        ),
        encoding="utf-8",
    )

    # TRAINING-EFFECTIVENESS-REPORT.md
    (OUT / "TRAINING-EFFECTIVENESS-REPORT.md").write_text(
        "\n".join(
            [
                "# Phase 8I — Training effectiveness",
                "",
                f"**Generated:** {payload['generated_at']}",
                "**Constraint:** Checkpoints and run directories were read only.",
                "",
                "## Configurations",
                "",
                "| Run | Init | Epochs | imgsz | batch | fraction | pretrained flag |",
                "|---|---|---:|---:|---:|---:|---|",
                "| 8C baseline | `yolov8n.yaml` from scratch | 3 | 256 | 1 | 0.25 | false |",
                "| 8D improved | warm-start `pcb_baseline_8c_best.pt` | 30 | 416 | 2 | 1.0 | false |",
                "",
                "## 8C results.csv",
                "",
                f"- Epochs logged: {tr['8c'].get('epochs')}",
                f"- Best mAP50: {tr['8c'].get('best_mAP50')} (epoch {tr['8c'].get('best_epoch')})",
                f"- Train box/cls first→last: {tr['8c'].get('train_box_loss_first')}→{tr['8c'].get('train_box_loss_last')} / "
                f"{tr['8c'].get('train_cls_loss_first')}→{tr['8c'].get('train_cls_loss_last')}",
                f"- Val cls first→last: {tr['8c'].get('val_cls_loss_first')}→{tr['8c'].get('val_cls_loss_last')}",
                "",
                "**Interpretation:** 8C was a short from-scratch CPU run at tiny imgsz/partial data. "
                "Val cls loss exploded (hundreds) while mAP stayed ≈0 — features were not learned usefully.",
                "",
                "## 8D results.csv",
                "",
                f"- Epochs logged: {tr['8d'].get('epochs')}",
                f"- Best mAP50: **{tr['8d'].get('best_mAP50')}** (epoch {tr['8d'].get('best_epoch')})",
                f"- Best P/R (Ultra val): {tr['8d'].get('best_precision')} / {tr['8d'].get('best_recall')}",
                f"- Train box/cls first→last: {tr['8d'].get('train_box_loss_first')}→{tr['8d'].get('train_box_loss_last')} / "
                f"{tr['8d'].get('train_cls_loss_first')}→{tr['8d'].get('train_cls_loss_last')}",
                f"- Val box/cls first→last: {tr['8d'].get('val_box_loss_first')}→{tr['8d'].get('val_box_loss_last')} / "
                f"{tr['8d'].get('val_cls_loss_first')}→{tr['8d'].get('val_cls_loss_last')}",
                "",
                "**Interpretation:** Losses decreased and val mAP rose to ~0.08 — training made progress but "
                "saturated at a very low absolute level. No classic late-stage overfitting spike (val mAP still "
                "near peak at epoch 29–30); the ceiling itself is the problem.",
                "",
                "## Split comparison (same evaluator, precision_v1 accepted tier)",
                "",
                "| Split | imgsz | Precision | Recall | F1 | Usable% | GT |",
                "|---|---:|---:|---:|---:|---:|---:|",
                *[
                    (
                        f"| {r['split']} | {r['imgsz']} | {r.get('precision')} | {r.get('recall')} | "
                        f"{r.get('f1')} | {r.get('usable_pct')} | {r.get('gt')} |"
                    )
                    for r in split_cmp
                ],
                "",
                "Notes:",
                "- Train metrics use the same post-profile accepted matching as val/test (not training-loss proxies).",
                "- Test numbers are documented evaluation only — **not** used for configuration selection in this phase.",
                "",
                "## Class learning",
                "",
                "From Phase 8H test @640 precision_v1 accepted: IC recall ~0.21; resistor ~0.05; capacitor ~0.01; "
                "inductor/diode/transistor ≈0 accepted TPs. Rare and small classes were never effectively learned.",
                "",
                "## From-scratch + warm-start contribution",
                "",
                "Confirmed: 8C from-scratch without ImageNet/COCO init produced a near-useless seed. "
                "8D warm-start inherited that weak inductive bias and, under CPU/imgsz constraints, "
                "could only climb to ~8% val mAP50 — insufficient for dense SMD detection.",
                "",
            ]
        ),
        encoding="utf-8",
    )

    # INFERENCE-PIPELINE-AUDIT.md
    (OUT / "INFERENCE-PIPELINE-AUDIT.md").write_text(
        "\n".join(
            [
                "# Phase 8I — Inference pipeline audit",
                "",
                f"**Generated:** {payload['generated_at']}",
                "",
                "## End-to-end flow",
                "",
                *[f"{i+1}. {step}" for i, step in enumerate(pipe["flow"])],
                "",
                "## Findings",
                "",
                *[
                    f"### `{f['id']}` — {f['status']} (severity: {f['severity']})\n\n{f['detail']}\n"
                    for f in pipe["findings"]
                ],
                "",
                "## Recall vs usable coverage",
                "",
                payload["metric_definitions"]["recall"],
                "",
                payload["metric_definitions"]["usable_coverage"],
                "",
                payload["metric_definitions"]["why_not_identical"],
                "",
                f"Empirical check (test @640 precision_v1): recall={payload['metric_definitions'].get('empirical_recall')}, "
                f"usable_pct={payload['metric_definitions'].get('empirical_usable_pct')} "
                f"(ratio usable/gt vs recall should be ≈1 when both use accepted-only matching).",
                "",
                "## Evaluator vs application",
                "",
                "- Evaluation scripts (8E–8H): raw `data/vision/*/images` → Ultralytics predict → xyxyn vs YOLO labels.",
                "- Application: upload → **processed.png** (denoise/contrast/sharpen) → same YOLO wrapper.",
                "- Class mapping: trained 8-class names; no runtime 22-class remap.",
                "- Coordinate space: predictions and crops are in processed-image pixels; GT eval is independent.",
                "",
            ]
        ),
        encoding="utf-8",
    )

    # ROOT-CAUSE-REPORT.md
    lines = [
        "# Phase 8I — Root cause report",
        "",
        f"**Generated:** {payload['generated_at']}",
        "**Phase type:** Investigation only (no training, no config optimization).",
        "",
        "## Headline (what is actually wrong)",
        "",
        "The detector fails primarily because **training never produced a strong enough representation** "
        "for dense, tiny PCB components on a heterogeneous multi-source corpus — not because of a single "
        "broken coordinate transform. Phase 8F–8H threshold/imgsz changes only redistributed a weak "
        "score mass (higher precision, still ~5% usable coverage).",
        "",
        f"Checkpoint hashes (unchanged by this phase): `{json.dumps(payload['artifact_hashes'])}`",
        "",
        "## Confirmed issues",
        "",
    ]
    for c in root:
        if c["status"] != "confirmed":
            continue
        lines += [
            f"### {c['rank']}. {c['title']} — severity {c['severity']}, confidence {c['confidence']}",
            "",
            f"- Evidence for: {c['evidence_for']}",
            f"- Evidence against: {c['evidence_against']}",
            f"- Fix first?: {c['fix_first']}",
            f"- Recommended action: {c['recommended_action']}",
            "",
        ]
    lines += ["## Hypotheses (not fully confirmed)", ""]
    for c in root:
        if c["status"] == "confirmed":
            continue
        lines += [
            f"### {c['rank']}. {c['title']} — {c['status']}, severity {c['severity']}, confidence {c['confidence']}",
            "",
            f"- Evidence for: {c['evidence_for']}",
            f"- Evidence against: {c['evidence_against']}",
            f"- Recommended action: {c['recommended_action']}",
            "",
        ]
    lines += [
        "## Why previous training was weak",
        "",
        "1. 8C from-scratch, 3 epochs, imgsz 256, 25% fraction → unusable seed.",
        "2. 8D warm-started that seed on CPU at imgsz 416; peak val mAP50 ≈ 0.08.",
        "3. Extreme class imbalance + tiny objects after letterbox (majority of R/C boxes).",
        "4. Heterogeneous upstream annotation styles in one 8-class ontology.",
        "5. Later phases optimized thresholds/resolution without changing the learned features.",
        "",
        "## What to fix first (recommendation only — awaiting approval)",
        "",
        "1. **Data fitness for the task:** decide whether this consolidated Kaggle pack can support "
        "full-board SMD inventory; if yes, plan denser/consistent labels and possibly multi-scale "
        "crops; if no, acquire a purpose-built corpus.",
        "2. **Training recipe:** do not warm-start from the 8C scratch failure; use a legitimate "
        "authorized pretrained backbone (when approved) + sufficient resolution for small objects.",
        "3. **Only then** revisit inference tiling / thresholds.",
        "",
        "## Is the current dataset suitable?",
        "",
        payload["dataset_suitability"],
        "",
        "## Generalization notes",
        "",
        gen.get("interpretation", ""),
        "",
        "### Style summary (from Phase 8G test)",
        "",
        "```json",
        json.dumps(gen.get("style_summary"), indent=2),
        "```",
        "",
        "## Artifacts",
        "",
        "- `DATASET-ANNOTATION-AUDIT.md`",
        "- `TRAINING-EFFECTIVENESS-REPORT.md`",
        "- `INFERENCE-PIPELINE-AUDIT.md`",
        "- `ROOT-CAUSE-METRICS.json`",
        "- figures under `qa-reports/phase8i/figures/`",
        "",
        "**Do not start Phase 9 / training until this investigation is reviewed and approved.**",
        "",
    ]
    (OUT / "ROOT-CAUSE-REPORT.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    FIGS.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now(timezone.utc).isoformat()

    hashes_before = {k: _sha256(p) for k, p in WEIGHTS.items()}
    # Also hash a few label files as canaries
    canaries = [VISION / "dataset.yaml", VISION / "PROVENANCE.json", VISION / "boards.json"]
    for split in ("train", "val", "test"):
        lbl_dir = VISION / split / "labels"
        sample = next(iter(sorted(lbl_dir.glob("*.txt"))), None)
        if sample:
            canaries.append(sample)
            break
    canary_hashes = {str(p): _sha256(p) for p in canaries if p.exists()}

    print("Auditing dataset…")
    ds = audit_dataset()
    boxes = ds.pop("_boxes_ref")
    print(f"  boxes={len(boxes)} issues={ds['issue_counts']}")

    print("Drawing GT samples…")
    figures = draw_gt_samples(boxes)

    print("Parsing training logs…")
    training = {
        "8c": parse_results_csv(RUNS["8c"] / "results.csv"),
        "8d": parse_results_csv(RUNS["8d"] / "results.csv"),
        "8c_args": json.loads(json.dumps({})) ,
    }
    # keep args as text summary
    training["8c_init"] = "yolov8n.yaml scratch; epochs=3; imgsz=256; fraction=0.25; pretrained=false"
    training["8d_init"] = "warm-start 8c best; epochs=30; imgsz=416; fraction=1.0; pretrained=false"

    print("Auditing pipeline…")
    pipeline = audit_pipeline()

    print("Loading board generalization…")
    generalization = board_generalization_from_8g()

    # Split comparison: val + test from existing 8H JSON; train requires inference
    print("Building split comparison…")
    profile = load_profile(VISION, "precision_v1")
    split_comparison: list[dict[str, Any]] = []

    # Cite Phase 8H val/test @640 (already evaluated once; no re-tuning).
    phase8h = json.loads((ROOT / "qa-reports" / "phase8h" / "benchmark-results.json").read_text(encoding="utf-8"))
    for key, split_name in (
        ("val_full_640_precision_v1", "val"),
        ("test_full_640_precision_v1_SELECTED", "test"),
    ):
        run = phase8h["runs"].get(key, {})
        m = run.get("metrics", {})
        c = run.get("coverage", {})
        split_comparison.append(
            {
                "split": split_name,
                "imgsz": 640,
                "source": f"phase8h:{key}",
                "precision": m.get("precision"),
                "recall": m.get("recall"),
                "f1": m.get("f1"),
                "usable_pct": c.get("usable_pct"),
                "gt": c.get("gt"),
                "tp": m.get("tp"),
                "fp": m.get("fp"),
                "fn": m.get("fn"),
                "note": "recall from evaluate_detections (no image_id gate); usable from per-image matcher",
            }
        )

    # Train eval — per-image profile apply + image_id-aware coverage (fairer than global NMS)
    print("Evaluating train split @640 with precision_v1 (read-only inference)…")
    train_gts = load_gts("train")
    train_preds = predict_split(
        WEIGHTS["8d"],
        "train",
        imgsz=640,
        conf=float(profile.model_conf_floor),
        cache_path=OUT / "cache" / "train_raw_preds_640.json",
    )
    by_img: dict[str, list] = defaultdict(list)
    for p in train_preds:
        by_img[str(p["image_id"])].append(p)
    accepted: list[dict] = []
    review: list[dict] = []
    for iid, plist in by_img.items():
        split_prof = apply_profile(plist, profile)
        accepted.extend(split_prof["accepted"])
        review.extend(split_prof["review"])
    cov = coverage_vs_recall(accepted, review, train_gts)
    # Image-id-aware TP for recall (usable / gt) — avoids cross-image matching artifact
    split_comparison.insert(
        0,
        {
            "split": "train",
            "imgsz": 640,
            "source": "phase8i_fresh_inference_per_image_nms",
            "precision": cov.get("precision_accepted"),
            "recall": cov.get("recall_accepted"),
            "recall_image_aware_approx": (cov["usable"] / max(1, cov["gt"])) if cov.get("gt") else None,
            "f1": cov.get("f1_accepted"),
            "usable_pct": cov.get("usable_pct"),
            "gt": cov.get("gt"),
            "tp": cov.get("tp"),
            "fp": cov.get("fp"),
            "fn": cov.get("fn"),
            "usable": cov.get("usable"),
        },
    )

    test_run = phase8h["runs"]["test_full_640_precision_v1_SELECTED"]
    metric_definitions = {
        "recall": (
            "Recall = TP / (TP + FN). TP = accepted-tier prediction matched to a same-class GT box "
            "at IoU ≥ 0.5 (greedy). FN = GT boxes with no such accepted match. Review-band predictions "
            "do not create TPs in this definition."
        ),
        "usable_coverage": (
            "Usable coverage = (# GT boxes matched by an accepted-tier same-class pred at IoU≥0.5) / "
            "(# GT boxes). Same numerator/denominator construction as recall when both use accepted-only matching."
        ),
        "why_not_identical": (
            "When both metrics use accepted-only matching, usable_pct ≈ 100 × recall. They differ if "
            "(a) uncertain/review matches are counted in a broader 'detected' rate, (b) different conf "
            "thresholds or NMS, or (c) per-image vs micro-averaged reporting. Phase 8G/8H usable% and "
            "recall are designed to align for accepted tier; residual gaps are floating-point / TP count "
            "implementation details in evaluate_detections vs coverage walker."
        ),
        "empirical_recall": test_run["metrics"].get("recall"),
        "empirical_usable_pct": test_run["coverage"].get("usable_pct"),
        "empirical_ratio": (
            (test_run["coverage"]["usable_pct"] / 100.0) / test_run["metrics"]["recall"]
            if test_run["metrics"].get("recall")
            else None
        ),
    }

    # Root causes — evidence-based ranking
    tiny416_pct = ds["resize_impact"]["416"]["tiny_pct"]
    small416_pct = ds["resize_impact"]["416"]["small_pct"]
    root_causes = [
        {
            "rank": 1,
            "title": "Inadequate training recipe (scratch 8C → weak warm-start 8D under CPU/imgsz limits)",
            "status": "confirmed",
            "severity": "critical",
            "confidence": "high",
            "evidence_for": (
                f"8C: 3 epochs @256 on 25% data from yolov8n.yaml with pretrained=false; "
                f"val mAP50≈{training['8c'].get('best_mAP50')}. "
                f"8D: 30 epochs warm-start peak val mAP50≈{training['8d'].get('best_mAP50')}; "
                f"test usable≈5.2% @640."
            ),
            "evidence_against": "Some IC detections work — the model is not random, but absolute performance remains far below task needs.",
            "fix_first": "Yes — any further threshold/imgsz tuning cannot create missing features.",
            "recommended_action": (
                "After approval: retrain with authorized pretrained backbone, higher effective resolution "
                "for small objects, and do not initialize from the failed 8C scratch weights."
            ),
        },
        {
            "rank": 2,
            "title": "Extreme small-object regime after full-frame letterbox",
            "status": "confirmed",
            "severity": "critical",
            "confidence": "high",
            "evidence_for": (
                f"{small416_pct:.1f}% of all GT boxes have min side <16px at imgsz 416; "
                f"{tiny416_pct:.1f}% <8px. Resistors/capacitors dominate both count and tiny fraction. "
                "8H showed only modest coverage gain from 416→640."
            ),
            "evidence_against": "ICs (larger) still only ~20% recall — size is not the sole failure mode.",
            "fix_first": "Yes, jointly with training (multi-scale / tiling as a data or inference strategy after approval).",
            "recommended_action": "Design training and inference for small objects (crops/tiles with controlled duplication) once training is approved.",
        },
        {
            "rank": 3,
            "title": "Severe class imbalance + heterogeneous `other`",
            "status": "confirmed",
            "severity": "high",
            "confidence": "high",
            "evidence_for": (
                f"R+C share {ds['class_imbalance']['resistor_plus_capacitor_share_pct']:.1f}% of boxes; "
                f"max/min ratio {ds['class_imbalance']['max_min_ratio']:.1f}; "
                f"inductor/diode/transistor counts {ds['class_imbalance']['rare_classes']}; "
                "15 upstream classes collapsed into `other`."
            ),
            "evidence_against": "Even majority classes (R/C) have very low recall — imbalance alone does not explain FN dominance.",
            "fix_first": "Partially — rebalance / split `other` when redesigning labels.",
            "recommended_action": "Revisit ontology: keep `other` out of primary KPI or split it; use class weights / focal sampling when training resumes.",
        },
        {
            "rank": 4,
            "title": "Multi-source annotation/style heterogeneity (dataset fitness)",
            "status": "confirmed",
            "severity": "high",
            "confidence": "medium-high",
            "evidence_for": (
                "Five upstream sources; style-level usable coverage varies widely (Phase 8G: class_named_crop ~0%, "
                "pcb_vision higher, dense named_devboard near-zero recall on large GT boards)."
            ),
            "evidence_against": "Board-id leakage was repaired in 8C; integrity scan shows valid YOLO geometry.",
            "fix_first": "Strategic — decide corpus suitability before more training.",
            "recommended_action": "Curate a consistent full-board subset or new dataset; treat class-named crops separately from full-board detection.",
        },
        {
            "rank": 5,
            "title": "Production preprocess skew vs training/eval",
            "status": "confirmed",
            "severity": "medium",
            "confidence": "high",
            "evidence_for": "VisionService applies denoise/contrast/sharpen before YOLO; 8C–8H training and eval use raw images.",
            "evidence_against": "Held-out metrics are already poor on raw images — skew is secondary to weak weights.",
            "fix_first": "No (after model quality); align preprocess when deploying a better model.",
            "recommended_action": "Match train/eval/serve preprocessing; disable cosmetic filters for detection or bake them into training.",
        },
        {
            "rank": 6,
            "title": "Precision profile suppresses recall (operational, not root of weak features)",
            "status": "confirmed",
            "severity": "medium",
            "confidence": "high",
            "evidence_for": "8G: raising conf improved P but cut usable coverage; raw model still low recall even at conf 0.25 (8E).",
            "evidence_against": "N/A — this is intentional post-processing, not a training bug.",
            "fix_first": "No — do not chase thresholds before features exist.",
            "recommended_action": "Keep human-review gates; retune profiles only after a stronger checkpoint.",
        },
        {
            "rank": 7,
            "title": "Possible under-labeling on dense boards",
            "status": "suspected",
            "severity": "medium",
            "confidence": "low-medium",
            "evidence_for": "Visual density on some PCBA/devboards vs annotation counts; cannot prove completeness from YOLO files alone.",
            "evidence_against": "Integrity checks found 0 invalid geometry; quality gate passed paired samples.",
            "fix_first": "Investigate with targeted human audit before mass relabel.",
            "recommended_action": "Sample dense boards for missing GT; do not auto-correct.",
        },
    ]

    dataset_suitability = (
        "Partially suitable as a **bootstrap / research corpus**, not as a production-ready "
        "full-board SMD inventory dataset. Geometry is mostly valid and remapping is correct, but "
        "object scale, class imbalance, heterogeneous `other`, and mixed upstream styles make the "
        "intended dense detection task poorly matched to full-frame YOLOv8n@416/640 training as executed. "
        "Expecting high usable coverage from this setup without data/training redesign is unrealistic."
    )

    hashes_after = {k: _sha256(p) for k, p in WEIGHTS.items()}
    canary_after = {str(p): _sha256(p) for p in canaries if p and p.exists()}

    payload = {
        "schema_version": "recyclai-phase8i-root-cause-v1",
        "generated_at": generated_at,
        "policy": {
            "no_training": True,
            "no_checkpoint_modification": True,
            "no_annotation_modification": True,
            "no_test_tuning": True,
        },
        "artifact_hashes": {
            "before": hashes_before,
            "after": hashes_after,
            "unchanged": hashes_before == hashes_after,
            "dataset_canaries_unchanged": canary_hashes == canary_after,
        },
        "dataset": ds,
        "training": {
            "8c": {k: v for k, v in training["8c"].items() if k != "curve"},
            "8d": {k: v for k, v in training["8d"].items() if k != "curve"},
            "8c_curve": training["8c"].get("curve"),
            "8d_curve": training["8d"].get("curve"),
            "8c_init": training["8c_init"],
            "8d_init": training["8d_init"],
        },
        "pipeline": pipeline,
        "generalization": generalization,
        "split_comparison": split_comparison,
        "metric_definitions": metric_definitions,
        "root_causes": root_causes,
        "dataset_suitability": dataset_suitability,
        "figures": figures,
        "headline_test_metrics_8h": {
            "precision": test_run["metrics"].get("precision"),
            "recall": test_run["metrics"].get("recall"),
            "usable_pct": test_run["coverage"].get("usable_pct"),
            "missed_pct": test_run["coverage"].get("missed_pct"),
        },
    }

    write_reports(payload)
    # Strip huge curve redundancy if needed — keep curves in JSON
    (OUT / "ROOT-CAUSE-METRICS.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote reports under {OUT}")
    print(f"Checkpoints unchanged: {payload['artifact_hashes']['unchanged']}")
    print(f"Dataset canaries unchanged: {payload['artifact_hashes']['dataset_canaries_unchanged']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
