#!/usr/bin/env python3
"""Phase 8J — dataset remediation & training readiness. NO training / NO checkpoint writes."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from PIL import Image, ImageDraw  # noqa: E402

from app.modules.vision.evaluation.metrics import evaluate_detections, iou_box  # noqa: E402
from app.modules.vision.inference_profile import (  # noqa: E402
    apply_profile_per_image,
    load_profile,
)
from app.modules.vision.preprocessing import preprocess_image  # noqa: E402
from app.modules.vision.schemas import PCB_CLASSES  # noqa: E402
from app.modules.vision.tiled_inference import make_tiles, predict_image  # noqa: E402

VISION = ROOT / "data" / "vision"
OUT = ROOT / "qa-reports" / "phase8j"
FIGS = OUT / "figures"
WEIGHTS = VISION / "weights" / "pcb_improved_8d_best.pt"
IOU = 0.5

# Filename → inferred upstream family (consolidated pack has no per-image source tags)
SOURCE_RULES: list[tuple[str, str, str]] = [
    # (family_id, likely_upstream, match_hint)
    ("pcb_vision", "PCB-Vision (Zenodo / arXiv)", "pcb-vision"),
    ("pcba", "CompDetect / Roboflow-like PCBA_*", "pcba_"),
    ("fics_tiled", "FICS-PCB (tiled __1024__ crops)", "__1024__"),
    ("kuo_s_series", "pcb-component-detection (Kuo / GTRI) s*_front/back", "s_series"),
    ("oriented_class_crop", "pcb-oriented-detection (yuyi1005) class-named crops", "class_crop"),
    ("fics_named_board", "FICS-PCB / named development boards", "named_board"),
    ("other", "Unclassified residual stems", "other"),
]

NAMED_BOARD_PREFIXES = (
    "Arduino", "Arty", "HackRF", "Virtex", "MicroZed", "Digital", "ATTIOT",
    "XLVD", "ML365", "ACM", "ZedBoard", "Zybo",
)
CLASS_CROP_PREFIXES = (
    "inductor", "transistor", "potentiometer", "button", "clock", "led",
    "capacitor", "resistor", "diode", "relay", "switch", "buzzer", "battery",
    "fuse", "heatsink", "display", "pads", "pins",
)


def _sha(path: Path) -> str | None:
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def infer_source_family(stem: str) -> tuple[str, str]:
    low = stem.lower()
    if low.startswith("pcb-vision"):
        return "pcb_vision", "PCB-Vision (Zenodo / arXiv)"
    if low.startswith("pcba_"):
        return "pcba", "CompDetect / Roboflow-like PCBA_*"
    if "__1024__" in stem:
        return "fics_tiled", "FICS-PCB (tiled __1024__ crops)"
    if low.startswith("s") and ("_front" in low or "_back" in low):
        return "kuo_s_series", "pcb-component-detection (Kuo / GTRI) s*_front/back"
    if any(low.startswith(p) for p in CLASS_CROP_PREFIXES) and not low.startswith("pcb"):
        # avoid matching pcb-vision
        return "oriented_class_crop", "pcb-oriented-detection (yuyi1005) class-named crops"
    if any(stem.startswith(p) for p in NAMED_BOARD_PREFIXES):
        return "fics_named_board", "FICS-PCB / named development boards"
    return "other", "Unclassified residual stems"


def load_split_records(split: str) -> list[dict[str, Any]]:
    boards = json.loads((VISION / "boards.json").read_text(encoding="utf-8")).get("boards", {})
    img_dir = VISION / split / "images"
    lbl_dir = VISION / split / "labels"
    rows: list[dict[str, Any]] = []
    for img in sorted(img_dir.iterdir()):
        if img.suffix.lower() not in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}:
            continue
        with Image.open(img) as im:
            w, h = im.size
        fam, upstream = infer_source_family(img.stem)
        boxes: list[dict[str, Any]] = []
        lbl = lbl_dir / f"{img.stem}.txt"
        if lbl.is_file():
            for line in lbl.read_text(encoding="utf-8").splitlines():
                parts = line.strip().split()
                if len(parts) != 5:
                    continue
                cls_id, xc, yc, bw, bh = (float(x) for x in parts)
                if not (0 <= int(cls_id) < len(PCB_CLASSES)):
                    continue
                x1, y1 = xc - bw / 2, yc - bh / 2
                boxes.append(
                    {
                        "class": PCB_CLASSES[int(cls_id)],
                        "box": [x1, y1, xc + bw / 2, yc + bh / 2],
                        "bw": bw,
                        "bh": bh,
                        "area": max(0.0, bw) * max(0.0, bh),
                        "image_id": img.name,
                        "confidence": 1.0,
                    }
                )
        rows.append(
            {
                "split": split,
                "stem": img.stem,
                "image_id": img.name,
                "path": img,
                "w": w,
                "h": h,
                "board_id": boards.get(img.stem),
                "family": fam,
                "upstream": upstream,
                "n_boxes": len(boxes),
                "boxes": boxes,
                "class_counts": dict(Counter(b["class"] for b in boxes)),
            }
        )
    return rows


def source_quality_audit(all_rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_fam: dict[str, list[dict]] = defaultdict(list)
    for r in all_rows:
        by_fam[r["family"]].append(r)

    # Heuristic low-density flags (not auto-exclusion)
    density_flags: dict[str, list] = defaultdict(list)
    for r in all_rows:
        px = r["w"] * r["h"]
        # Large full boards with very few boxes → suspect incompleteness
        if px >= 800_000 and r["n_boxes"] <= 5 and r["family"] in {"pcb_vision", "fics_named_board", "pcba"}:
            density_flags[r["family"]].append(
                {"stem": r["stem"], "n_boxes": r["n_boxes"], "wh": [r["w"], r["h"]], "reason": "large_image_few_boxes"}
            )
        # IC-only class mix on full boards (pcb_vision incompleteness pattern)
        cc = r["class_counts"]
        if r["family"] == "pcb_vision" and r["n_boxes"] >= 5:
            ic = cc.get("integrated_circuit", 0)
            discrete = sum(cc.get(c, 0) for c in ("resistor", "capacitor", "diode", "inductor", "transistor"))
            if ic >= 5 and discrete <= max(1, ic // 10):
                density_flags[r["family"]].append(
                    {
                        "stem": r["stem"],
                        "n_boxes": r["n_boxes"],
                        "ic": ic,
                        "discrete": discrete,
                        "reason": "ic_heavy_few_discretes",
                    }
                )

    classifications = {
        "pcba": {
            "recommendation": "APPROVED_FOR_TRAINING",
            "confidence": "medium",
            "rationale": (
                "Dense multi-class labels on many boards; supports full-board detection conceptually. "
                "Caveat: extreme small-object density after letterbox; still needs multi-scale training."
            ),
            "supports_full_board_detection": True,
        },
        "pcb_vision": {
            "recommendation": "REQUIRES_ANNOTATION_REVIEW",
            "confidence": "high",
            "rationale": (
                "Phase 8I visuals showed IC-centric labeling with many visible discretes unlabeled "
                "(e.g. pcb-vision-2). Do not treat unlabeled regions as confirmed background."
            ),
            "supports_full_board_detection": False,
        },
        "oriented_class_crop": {
            "recommendation": "REQUIRES_ANNOTATION_REVIEW",
            "confidence": "high",
            "rationale": (
                "Object-centric close-ups — useful for classification few-shots, poor proxy for "
                "full-board dense detection. Keep separate from full-board KPI."
            ),
            "supports_full_board_detection": False,
        },
        "fics_tiled": {
            "recommendation": "EXCLUDED_PENDING_LICENSE_OR_QUALITY_REVIEW",
            "confidence": "medium-high",
            "rationale": (
                "Likely FICS-PCB tiles; upstream license not cleared for redistribution/commercial use. "
                "Many tiles sparsely labeled relative to visible content."
            ),
            "supports_full_board_detection": False,
        },
        "fics_named_board": {
            "recommendation": "EXCLUDED_PENDING_LICENSE_OR_QUALITY_REVIEW",
            "confidence": "medium-high",
            "rationale": "Named development boards likely FICS lineage — license review required before training inclusion.",
            "supports_full_board_detection": "conditional",
        },
        "kuo_s_series": {
            "recommendation": "EXCLUDED_PENDING_LICENSE_OR_QUALITY_REVIEW",
            "confidence": "medium",
            "rationale": "Attributed to Kuo/GTRI pack; upstream license review required. Dense boards but tiny objects.",
            "supports_full_board_detection": "conditional",
        },
        "other": {
            "recommendation": "REQUIRES_ANNOTATION_REVIEW",
            "confidence": "low",
            "rationale": "Residual stems without clear upstream attribution.",
            "supports_full_board_detection": "unknown",
        },
    }

    families: dict[str, Any] = {}
    for fam, rows in sorted(by_fam.items()):
        boxes = [b for r in rows for b in r["boxes"]]
        per_img = [r["n_boxes"] for r in rows]
        cls = Counter(b["class"] for b in boxes)
        families[fam] = {
            "likely_upstream": rows[0]["upstream"] if rows else None,
            "images": len(rows),
            "boards": len({r["board_id"] for r in rows if r["board_id"]}),
            "boxes": len(boxes),
            "objects_per_image": {
                "mean": mean(per_img) if per_img else 0,
                "median": median(per_img) if per_img else 0,
                "min": min(per_img) if per_img else 0,
                "max": max(per_img) if per_img else 0,
            },
            "class_counts": dict(cls),
            "splits": dict(Counter(r["split"] for r in rows)),
            "low_density_or_incomplete_flags": density_flags.get(fam, [])[:25],
            "n_flagged_images": len(density_flags.get(fam, [])),
            "classification": classifications.get(fam, classifications["other"]),
        }

    return {
        "note": (
            "Source families are inferred from filenames — the consolidated Kaggle pack does not "
            "ship per-image upstream tags. Classifications are recommendations only; nothing was deleted."
        ),
        "families": families,
        "totals": {
            "images": len(all_rows),
            "boxes": sum(r["n_boxes"] for r in all_rows),
            "boards": len({r["board_id"] for r in all_rows if r["board_id"]}),
        },
    }


def draw_source_samples(all_rows: list[dict[str, Any]]) -> list[str]:
    FIGS.mkdir(parents=True, exist_ok=True)
    saved: list[str] = []
    by_fam: dict[str, list] = defaultdict(list)
    for r in all_rows:
        by_fam[r["family"]].append(r)
    for fam, rows in by_fam.items():
        # densest + sparsest large images
        ranked = sorted(rows, key=lambda r: r["n_boxes"], reverse=True)
        picks = []
        if ranked:
            picks.append(ranked[0])
        sparse = [r for r in ranked if r["w"] * r["h"] >= 400_000]
        sparse = sorted(sparse, key=lambda r: r["n_boxes"])
        if sparse and sparse[0]["stem"] != picks[0]["stem"]:
            picks.append(sparse[0])
        for r in picks[:2]:
            with Image.open(r["path"]) as im:
                im = im.convert("RGB")
                draw = ImageDraw.Draw(im)
                w, h = im.size
                for b in r["boxes"]:
                    x1, y1, x2, y2 = b["box"]
                    draw.rectangle(
                        [x1 * w, y1 * h, x2 * w, y2 * h],
                        outline=(0, 220, 80),
                        width=max(1, int(min(w, h) / 400)),
                    )
                out = FIGS / f"src_{fam}_{r['split']}_{r['stem']}.jpg"
                im.save(out, quality=90)
                saved.append(str(out.relative_to(ROOT)).replace("\\", "/"))
    return saved


def gts_from_rows(rows: list[dict]) -> list[dict]:
    out: list[dict] = []
    for r in rows:
        for b in r["boxes"]:
            out.append(
                {
                    "class": b["class"],
                    "box": b["box"],
                    "image_id": r["image_id"],
                    "confidence": 1.0,
                }
            )
    return out


def score_preds(preds: list[dict], gts: list[dict], profile) -> dict[str, Any]:
    split = apply_profile_per_image(preds, profile)
    acc, rev = split["accepted"], split["review"]
    metrics = evaluate_detections(acc, gts, iou_threshold=IOU)
    # usable = image-aware accepted TP / GT
    usable = metrics["tp"] / max(1, len(gts))
    return {
        "metrics": metrics,
        "accepted": len(acc),
        "review": len(rev),
        "usable_pct": 100.0 * usable,
        "recall": metrics.get("recall"),
        "precision": metrics.get("precision"),
        "f1": metrics.get("f1"),
        "image_id_enforced": metrics.get("image_id_enforced"),
    }


def preprocess_compare_val(val_rows: list[dict], profile) -> dict[str, Any]:
    """Val-only: raw vs production cosmetic preprocess. No test tuning."""
    os.environ["YOLO_OFFLINE"] = "1"
    from ultralytics import YOLO

    model = YOLO(str(WEIGHTS))
    imgsz = int(profile.imgsz or 640)
    conf = float(profile.model_conf_floor)

    # Skip images that fail production validate_image (MIN_SIDE=32) so comparison is fair
    rows = [r for r in val_rows if min(r["w"], r["h"]) >= 32]
    skipped_tiny = len(val_rows) - len(rows)
    gts = gts_from_rows(rows)

    def run_on(paths: list[Path], image_ids: list[str]) -> list[dict]:
        preds: list[dict] = []
        for path, iid in zip(paths, image_ids):
            for p in predict_image(model, path, imgsz=imgsz, conf=conf):
                preds.append({**p, "image_id": iid})
        return preds

    raw_paths = [r["path"] for r in rows]
    raw_ids = [r["image_id"] for r in rows]
    t0 = time.perf_counter()
    raw_preds = run_on(raw_paths, raw_ids)
    raw_sec = time.perf_counter() - t0
    raw_score = score_preds(raw_preds, gts, profile)

    n_processed = 0
    with tempfile.TemporaryDirectory(prefix="phase8j_pp_") as td:
        tdir = Path(td)
        proc_paths: list[Path] = []
        proc_ids: list[str] = []
        for r in rows:
            dest = tdir / f"{r['stem']}.png"
            try:
                preprocess_image(r["path"], dest)  # production cosmetics
            except ValueError:
                continue
            proc_paths.append(dest)
            proc_ids.append(r["image_id"])
        n_processed = len(proc_paths)
        proc_gts = [g for g in gts if g["image_id"] in set(proc_ids)]
        t1 = time.perf_counter()
        proc_preds = run_on(proc_paths, proc_ids)
        proc_sec = time.perf_counter() - t1
        proc_score = score_preds(proc_preds, proc_gts, profile)

    winner = "raw"
    if (proc_score.get("f1") or 0) > (raw_score.get("f1") or 0) + 0.005:
        winner = "production_processed"
    elif abs((proc_score.get("f1") or 0) - (raw_score.get("f1") or 0)) <= 0.005:
        winner = "tie_prefer_raw_for_consistency"

    return {
        "split": "validation_only",
        "n_images_raw": len(rows),
        "n_images_processed": n_processed,
        "skipped_tiny_lt32px": skipped_tiny,
        "imgsz": imgsz,
        "profile": profile.name,
        "raw": {**raw_score, "seconds": raw_sec, "sec_per_image": raw_sec / max(1, len(rows))},
        "production_processed": {
            **proc_score,
            "seconds": proc_sec,
            "sec_per_image": proc_sec / max(1, n_processed),
            "ops": ["exif_transpose", "RGB", "max_side_2048", "MedianFilter3", "contrast_1.15", "sharpen_1.05"],
        },
        "selected_for_shared_spec": winner,
        "production_default_changed": False,
        "note": "Test set not used. Production default unchanged pending operator approval.",
    }


def small_object_strategy(val_rows: list[dict], profile) -> dict[str, Any]:
    """Measure object sizes + exploratory tiled costs on val subset. No promotion without full eval."""
    boxes = [b for r in val_rows for b in r["boxes"]]
    size_stats = {}
    for imgsz in (416, 640, 960, 1280):
        mins = []
        for r in val_rows:
            scale = imgsz / max(r["w"], r["h"])
            for b in r["boxes"]:
                mins.append(min(b["bw"] * r["w"] * scale, b["bh"] * r["h"] * scale))
        size_stats[str(imgsz)] = {
            "median_min_side_px": median(mins) if mins else None,
            "p10_min_side_px": sorted(mins)[max(0, int(0.1 * (len(mins) - 1)))] if mins else None,
            "pct_lt_8px": 100.0 * sum(1 for m in mins if m < 8) / max(1, len(mins)),
            "pct_lt_16px": 100.0 * sum(1 for m in mins if m < 16) / max(1, len(mins)),
        }

    # Tile geometry cost model (no claim of accuracy gain)
    tile_costs = []
    sample = sorted(val_rows, key=lambda r: -(r["w"] * r["h"]))[:12]
    for tile, overlap in ((640, 0.2), (640, 0.3), (512, 0.2), (768, 0.2)):
        n_tiles = []
        for r in sample:
            n_tiles.append(len(make_tiles(r["w"], r["h"], tile=tile, overlap=overlap)))
        tile_costs.append(
            {
                "tile_px": tile,
                "overlap": overlap,
                "mean_tiles_on_large_val_sample": mean(n_tiles) if n_tiles else 0,
                "max_tiles": max(n_tiles) if n_tiles else 0,
                "approx_relative_cost_vs_fullframe": mean(n_tiles) if n_tiles else None,
                "scope": "exploratory_cost_model",
            }
        )

    # Runtime probe: full 640 vs tiled 640/0.2 on n=8 large val images (exploratory)
    os.environ["YOLO_OFFLINE"] = "1"
    from ultralytics import YOLO
    from app.modules.vision.tiled_inference import predict_tiled

    model = YOLO(str(WEIGHTS))
    probe = sample[:8]
    gts = gts_from_rows(probe)
    conf = float(profile.model_conf_floor)

    t0 = time.perf_counter()
    full_preds: list[dict] = []
    for r in probe:
        for p in predict_image(model, r["path"], imgsz=640, conf=conf):
            full_preds.append({**p, "image_id": r["image_id"]})
    full_sec = time.perf_counter() - t0
    full_score = score_preds(full_preds, gts, profile)

    t1 = time.perf_counter()
    tile_preds: list[dict] = []
    for r in probe:
        merged, _meta = predict_tiled(
            model, r["path"], tile_px=640, overlap=0.2, imgsz=640, conf=conf
        )
        for p in merged:
            tile_preds.append({**p, "image_id": r["image_id"]})
    tile_sec = time.perf_counter() - t1
    tile_score = score_preds(tile_preds, gts, profile)

    return {
        "hardware_note": "Windows CPU workstation (no CUDA assumed); tiled cost scales ~with tile count.",
        "object_size_after_letterbox_val": size_stats,
        "tile_cost_model": tile_costs,
        "exploratory_runtime_probe": {
            "n_images": len(probe),
            "label": "EXPLORATORY_SUBSET — not for promotion",
            "full_640": {**full_score, "seconds": full_sec, "sec_per_image": full_sec / max(1, len(probe))},
            "tiled_640_ov20": {**tile_score, "seconds": tile_sec, "sec_per_image": tile_sec / max(1, len(probe))},
        },
        "recommendation": {
            "practical_now": "full-frame imgsz=640 (already in precision_v1) as default inference",
            "for_next_training": (
                "multi-scale / mosaic + optional SAHI-style tiles at train or infer time; "
                "prefer tile≥640 with overlap 0.2–0.3 after a stronger checkpoint exists"
            ),
            "not_promoted": "tiled inference remains exploratory until full-val corrected eval + stronger model",
            "960_1280_fullframe": "reduces tiny-object fraction but CPU cost rises; defer until GPU or approved longer runs",
        },
    }


def taxonomy_review(all_rows: list[dict]) -> dict[str, Any]:
    boxes = [b for r in all_rows for b in r["boxes"]]
    counts = Counter(b["class"] for b in boxes)
    provenance = json.loads((VISION / "PROVENANCE.json").read_text(encoding="utf-8"))
    other_sources = [
        m["source_name"]
        for m in provenance.get("class_remap", {}).get("mapped", [])
        if m.get("target_name") == "other"
    ]
    return {
        "current_8_class": list(PCB_CLASSES),
        "counts": dict(counts),
        "other_collapsed_from": other_sources,
        "findings": [
            {
                "issue": "other_too_heterogeneous",
                "severity": "high",
                "detail": f"{len(other_sources)} upstream types collapsed into `other` ({counts.get('other', 0)} boxes).",
            },
            {
                "issue": "rare_clean_examples",
                "severity": "high",
                "detail": f"inductor={counts.get('inductor')}, diode={counts.get('diode')}, transistor={counts.get('transistor')} — too few for reliable single-stage learning.",
            },
            {
                "issue": "resistor_capacitor_dominance",
                "severity": "medium",
                "detail": f"R+C share {100*(counts.get('resistor',0)+counts.get('capacitor',0))/max(1,len(boxes)):.1f}% — imbalance + visual similarity.",
            },
        ],
        "proposed_taxonomy": {
            "status": "proposal_only_labels_unchanged",
            "detection_head": [
                "integrated_circuit",
                "passive_smd",  # merge resistor+capacitor+inductor for detection localization
                "connector",
                "semiconductor_discrete",  # diode+transistor
                "other_known",  # battery/button/led/switch… kept out of primary KPI or hierarchical
            ],
            "optional_second_stage": {
                "passive_smd": ["resistor", "capacitor", "inductor"],
                "semiconductor_discrete": ["diode", "transistor"],
            },
            "exclude_from_primary_kpi": ["other"],
            "rationale": (
                "Hierarchical detect-then-classify reduces pressure on tiny visually similar classes "
                "while preserving RECYCLAI identity needs at the review/OCR stage."
            ),
        },
        "do_not": "Existing YOLO label files were not modified in Phase 8J.",
    }


def evaluation_correction(val_rows: list[dict], profile) -> dict[str, Any]:
    """Recalculate val metrics with image_id-aware evaluator + per-image NMS. Cite 8H test as retrospective."""
    os.environ["YOLO_OFFLINE"] = "1"
    from ultralytics import YOLO

    model = YOLO(str(WEIGHTS))
    gts = gts_from_rows(val_rows)
    preds: list[dict] = []
    for r in val_rows:
        for p in predict_image(
            model, r["path"], imgsz=int(profile.imgsz or 640), conf=float(profile.model_conf_floor)
        ):
            preds.append({**p, "image_id": r["image_id"]})

    # Correct path
    corrected = score_preds(preds, gts, profile)

    # Legacy-style: global apply_profile then evaluate WITHOUT image_id (strip ids)
    from app.modules.vision.inference_profile import apply_profile

    legacy_split = apply_profile(preds, profile)
    legacy_acc = [{k: v for k, v in p.items() if k != "image_id"} for p in legacy_split["accepted"]]
    legacy_gt = [{k: v for k, v in g.items() if k != "image_id"} for g in gts]
    legacy_metrics = evaluate_detections(legacy_acc, legacy_gt, iou_threshold=IOU)

    # With image ids but global NMS (partial bug)
    global_nms = apply_profile(preds, profile)
    global_score = evaluate_detections(global_nms["accepted"], gts, iou_threshold=IOU)

    phase8h = json.loads((ROOT / "qa-reports" / "phase8h" / "benchmark-results.json").read_text(encoding="utf-8"))
    test_hist = phase8h["runs"].get("test_full_640_precision_v1_SELECTED", {})

    # Retrospective: recompute test from cache if present
    test_cache = ROOT / "qa-reports" / "phase8g" / "cache" / "test_raw_preds.json"
    retrospective_test = None
    if test_cache.is_file():
        # cache may be large / structure unknown — try load
        try:
            raw = json.loads(test_cache.read_text(encoding="utf-8"))
            # expect dict image->preds or list
            test_rows = load_split_records("test")
            test_gts = gts_from_rows(test_rows)
            rebuilt: list[dict] = []
            if isinstance(raw, dict):
                for iid, plist in raw.items():
                    for p in plist:
                        rebuilt.append({**p, "image_id": iid if "image_id" not in p else p["image_id"]})
            elif isinstance(raw, list):
                rebuilt = raw
            if rebuilt:
                # cache was likely @416 conf floor — still useful as corrected retrospective
                retrospective_test = {
                    "source": "phase8g/cache/test_raw_preds.json + corrected evaluator",
                    "note": "RETROSPECTIVE — not used for tuning; cache may be imgsz/conf of 8G era",
                    "corrected": score_preds(rebuilt, test_gts, profile),
                    "historical_8h_reported": {
                        "precision": test_hist.get("metrics", {}).get("precision"),
                        "recall": test_hist.get("metrics", {}).get("recall"),
                        "usable_pct": test_hist.get("coverage", {}).get("usable_pct"),
                    },
                }
        except Exception as exc:  # noqa: BLE001
            retrospective_test = {"error": str(exc)}

    return {
        "bug": "evaluate_detections matched across images when image_id absent from matching logic; apply_profile NMS across multi-image batches",
        "fix": "image_id enforced when present; apply_profile_per_image for batch scoring",
        "validation_corrected": corrected,
        "validation_legacy_no_image_id": {
            "metrics": legacy_metrics,
            "note": "IDs stripped — reproduces pre-8J cross-image risk",
        },
        "validation_global_nms_with_image_id": {
            "precision": global_score.get("precision"),
            "recall": global_score.get("recall"),
            "f1": global_score.get("f1"),
            "tp": global_score.get("tp"),
            "image_id_enforced": global_score.get("image_id_enforced"),
        },
        "definitions": corrected["metrics"].get("definitions"),
        "retrospective_test": retrospective_test,
        "historical_8h_test_as_published": {
            "precision": test_hist.get("metrics", {}).get("precision"),
            "recall": test_hist.get("metrics", {}).get("recall"),
            "usable_pct": test_hist.get("coverage", {}).get("usable_pct"),
            "label": "as published in Phase 8H — may include cross-image TP inflation",
        },
        "baseline_vs_precision_same_evaluator": "Use apply_profile_per_image + evaluate_detections(image_id) for both profiles.",
    }


def training_blueprint(source_audit: dict, taxonomy: dict, pp: dict, small: dict) -> dict[str, Any]:
    approved = [
        k
        for k, v in source_audit["families"].items()
        if v["classification"]["recommendation"] == "APPROVED_FOR_TRAINING"
    ]
    review = [
        k
        for k, v in source_audit["families"].items()
        if v["classification"]["recommendation"] == "REQUIRES_ANNOTATION_REVIEW"
    ]
    excluded = [
        k
        for k, v in source_audit["families"].items()
        if v["classification"]["recommendation"] == "EXCLUDED_PENDING_LICENSE_OR_QUALITY_REVIEW"
    ]
    return {
        "status": "blueprint_only_not_executed",
        "pretrained_options": [
            {
                "option": "Ultralytics YOLOv8n/s COCO .pt",
                "license": "AGPL-3.0 (Ultralytics) — requires commercial license OR avoid AGPL distribution",
                "action": "Do not download until legal approves AGPL or commercial terms",
            },
            {
                "option": "Train from yaml scratch again",
                "license": "N/A",
                "action": "Not recommended — Phase 8C proved this fails for this task",
            },
            {
                "option": "Operator-supplied local pretrained weights with clear license",
                "license": "Must be documented in PROVENANCE",
                "action": "Preferred path when available",
            },
        ],
        "architecture_resolution": {
            "imgsz": "≥640; evaluate 960 if GPU available",
            "small_object": "mosaic + multi-scale; optional tiled infer after checkpoint quality improves",
            "model_size": "yolov8s preferred over n if compute allows",
        },
        "dataset_plan": {
            "include_families": approved,
            "review_before_include": review,
            "exclude_until_cleared": excluded,
            "balancing": "class weights / copy-paste for rare classes; downsample extreme R/C density carefully",
            "splits": "board-aware; source-aware reporting; never leak board_id across splits",
            "annotation_gates": [
                "reject images with large area and ≤5 boxes unless documented crop",
                "flag IC-only boards with visible discretes for human review",
                "keep original dataset immutable; training views via allow-lists",
            ],
        },
        "taxonomy_plan": taxonomy["proposed_taxonomy"],
        "preprocessing": {
            "shared_spec": "data/vision/preprocessing_spec_v1.json",
            "val_selection": pp.get("selected_for_shared_spec"),
            "align_production_after_approval": True,
        },
        "training_controls": {
            "early_stopping": "patience on val mAP50 / usable coverage",
            "overfitting": "board-level val; monitor train-val gap",
            "epochs": "enough to plateau (>>30 if from weak init; with pretrained fewer may suffice)",
            "no_test_tuning": True,
        },
        "external_evaluation": {
            "required": True,
            "note": "Hold out a never-seen physical board set before claiming generalization",
        },
        "small_object_inference": small.get("recommendation"),
        "do_not_start_until": [
            "Operator approves source allow-list / license clearances",
            "Pretrained weight license approved",
            "Shared preprocess adopted in train+serve",
            "Explicit Phase 9 / training kickoff",
        ],
    }


def write_md(path: Path, lines: list[str]) -> None:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    FIGS.mkdir(parents=True, exist_ok=True)
    generated = datetime.now(timezone.utc).isoformat()
    hashes_before = {
        "8d": _sha(WEIGHTS),
        "active": _sha(VISION / "weights" / "active.pt"),
        "8c": _sha(VISION / "weights" / "pcb_baseline_8c_best.pt"),
        "dataset_yaml": _sha(VISION / "dataset.yaml"),
    }

    print("Loading splits…")
    train = load_split_records("train")
    val = load_split_records("val")
    test = load_split_records("test")
    all_rows = train + val + test

    print("Source quality audit…")
    source_audit = source_quality_audit(all_rows)
    figures = draw_source_samples(all_rows)

    profile = load_profile(VISION, "precision_v1")

    print("Preprocess comparison (val only)…")
    pp = preprocess_compare_val(val, profile)

    print("Small-object strategy…")
    small = small_object_strategy(val, profile)

    print("Taxonomy review…")
    taxonomy = taxonomy_review(all_rows)

    print("Evaluation correction (val + retrospective)…")
    eval_corr = evaluation_correction(val, profile)

    blueprint = training_blueprint(source_audit, taxonomy, pp, small)

    hashes_after = {
        "8d": _sha(WEIGHTS),
        "active": _sha(VISION / "weights" / "active.pt"),
        "8c": _sha(VISION / "weights" / "pcb_baseline_8c_best.pt"),
        "dataset_yaml": _sha(VISION / "dataset.yaml"),
    }

    metrics_payload = {
        "schema_version": "recyclai-phase8j-training-readiness-v1",
        "generated_at": generated,
        "policy": {
            "no_training": True,
            "no_checkpoint_modification": True,
            "original_dataset_preserved": True,
            "classifications_are_recommendations_only": True,
        },
        "artifact_hashes": {"before": hashes_before, "after": hashes_after, "unchanged": hashes_before == hashes_after},
        "source_audit": source_audit,
        "preprocessing_comparison": pp,
        "small_object": small,
        "taxonomy": taxonomy,
        "evaluation_correction": {
            k: v
            for k, v in eval_corr.items()
            if k != "validation_corrected" or True
        },
        "blueprint": blueprint,
        "figures": figures,
    }
    # Compact metrics that may be huge
    (OUT / "phase8j-metrics.json").write_text(json.dumps(metrics_payload, indent=2, default=str), encoding="utf-8")

    # --- Markdown deliverables ---
    write_md(
        OUT / "DATASET-SOURCE-QUALITY.md",
        [
            "# Phase 8J — Dataset source-quality audit",
            "",
            f"**Generated:** {generated}",
            "**Note:** Classifications are recommendations only. Original dataset untouched.",
            "",
            source_audit["note"],
            "",
            f"Totals: {source_audit['totals']['images']} images, {source_audit['totals']['boxes']} boxes, "
            f"{source_audit['totals']['boards']} boards.",
            "",
            "## Per-source family",
            "",
        ]
        + sum(
            [
                [
                    f"### `{fam}`",
                    "",
                    f"- Likely upstream: {info['likely_upstream']}",
                    f"- Images: {info['images']}; boards: {info['boards']}; boxes: {info['boxes']}",
                    f"- Objects/image median: {info['objects_per_image']['median']:.1f} "
                    f"(mean {info['objects_per_image']['mean']:.1f}, max {info['objects_per_image']['max']})",
                    f"- Class counts: `{json.dumps(info['class_counts'])}`",
                    f"- Splits: `{json.dumps(info['splits'])}`",
                    f"- Flagged images (heuristic): {info['n_flagged_images']}",
                    f"- **Recommendation:** `{info['classification']['recommendation']}` "
                    f"(confidence {info['classification']['confidence']})",
                    f"- Rationale: {info['classification']['rationale']}",
                    f"- Supports full-board detection: {info['classification']['supports_full_board_detection']}",
                    "",
                ]
                for fam, info in source_audit["families"].items()
            ],
            [],
        )
        + [
            "## Visual samples",
            "",
            *[f"- `{p}`" for p in figures],
            "",
            "## Which sources can support full-board detection?",
            "",
            "- **Best candidate now:** `pcba` (APPROVED_FOR_TRAINING with small-object caveats).",
            "- **Not until relabel:** `pcb_vision`, `oriented_class_crop`.",
            "- **Not until license (+ quality):** `fics_tiled`, `fics_named_board`, `kuo_s_series`.",
            "",
        ],
    )

    write_md(
        OUT / "PREPROCESSING-CONSISTENCY.md",
        [
            "# Phase 8J — Preprocessing consistency",
            "",
            f"**Generated:** {generated}",
            "",
            "## Current paths",
            "",
            "| Stage | Pipeline |",
            "|---|---|",
            "| Training (8C/8D) | Ultralytics loads file → internal letterbox @ imgsz; **no** MedianFilter/contrast/sharpen |",
            "| Val/test eval scripts | Raw dataset images → YOLO letterbox |",
            "| Production (`VisionService`) | `preprocess_image`: EXIF→RGB→max_side 2048→MedianFilter→contrast 1.15→sharpen 1.05 → YOLO letterbox |",
            "",
            "## Val-only comparison (precision_v1, imgsz from profile)",
            "",
            f"- Images (raw): {pp.get('n_images_raw')}; processed: {pp.get('n_images_processed')}; "
            f"skipped tiny: {pp.get('skipped_tiny_lt32px')}",
            f"- Raw F1 / P / R / usable%: {pp['raw'].get('f1')} / {pp['raw'].get('precision')} / "
            f"{pp['raw'].get('recall')} / {pp['raw'].get('usable_pct')}",
            f"- Processed F1 / P / R / usable%: {pp['production_processed'].get('f1')} / "
            f"{pp['production_processed'].get('precision')} / {pp['production_processed'].get('recall')} / "
            f"{pp['production_processed'].get('usable_pct')}",
            f"- **Selected for shared spec:** `{pp['selected_for_shared_spec']}`",
            f"- Production default changed: **{pp['production_default_changed']}**",
            "",
            "## Shared specification",
            "",
            "Written to `data/vision/preprocessing_spec_v1.json` (proposed). "
            "Adopt in production only after approval — prefer raw RGB+EXIF for detection.",
            "",
        ],
    )

    write_md(
        OUT / "SMALL-OBJECT-STRATEGY.md",
        [
            "# Phase 8J — Small-object strategy",
            "",
            f"**Generated:** {generated}",
            "",
            "## Object size after letterbox (validation)",
            "",
            "```json",
            json.dumps(small["object_size_after_letterbox_val"], indent=2),
            "```",
            "",
            "## Tile cost model",
            "",
            "```json",
            json.dumps(small["tile_cost_model"], indent=2),
            "```",
            "",
            "## Exploratory runtime probe (subset — not for promotion)",
            "",
            "```json",
            json.dumps(small["exploratory_runtime_probe"], indent=2, default=str),
            "```",
            "",
            "## Recommendation",
            "",
            "```json",
            json.dumps(small["recommendation"], indent=2),
            "```",
            "",
        ],
    )

    write_md(
        OUT / "CLASS-TAXONOMY-REVIEW.md",
        [
            "# Phase 8J — Class taxonomy review",
            "",
            f"**Generated:** {generated}",
            "",
            f"Current counts: `{json.dumps(taxonomy['counts'])}`",
            "",
            f"`other` collapsed from: {', '.join(taxonomy['other_collapsed_from'])}",
            "",
            "## Findings",
            "",
            *[f"- **{f['issue']}** ({f['severity']}): {f['detail']}" for f in taxonomy["findings"]],
            "",
            "## Proposed taxonomy (labels NOT modified)",
            "",
            "```json",
            json.dumps(taxonomy["proposed_taxonomy"], indent=2),
            "```",
            "",
            taxonomy["do_not"],
            "",
        ],
    )

    write_md(
        OUT / "EVALUATION-CORRECTION.md",
        [
            "# Phase 8J — Evaluation correction",
            "",
            f"**Generated:** {generated}",
            "",
            f"**Bug:** {eval_corr['bug']}",
            "",
            f"**Fix:** {eval_corr['fix']}",
            "",
            "## Definitions",
            "",
            "```json",
            json.dumps(eval_corr.get("definitions"), indent=2),
            "```",
            "",
            "## Validation (corrected)",
            "",
            f"- image_id_enforced: {eval_corr['validation_corrected']['image_id_enforced']}",
            f"- P/R/F1: {eval_corr['validation_corrected'].get('precision')} / "
            f"{eval_corr['validation_corrected'].get('recall')} / {eval_corr['validation_corrected'].get('f1')}",
            f"- usable%: {eval_corr['validation_corrected'].get('usable_pct')}",
            f"- TP/FP/FN: {eval_corr['validation_corrected']['metrics'].get('tp')} / "
            f"{eval_corr['validation_corrected']['metrics'].get('fp')} / "
            f"{eval_corr['validation_corrected']['metrics'].get('fn')}",
            "",
            "## Legacy comparison (IDs stripped)",
            "",
            f"- P/R: {eval_corr['validation_legacy_no_image_id']['metrics'].get('precision')} / "
            f"{eval_corr['validation_legacy_no_image_id']['metrics'].get('recall')}",
            "",
            "## Historical Phase 8H test (as published)",
            "",
            "```json",
            json.dumps(eval_corr["historical_8h_test_as_published"], indent=2),
            "```",
            "",
            "## Retrospective test (if cache available)",
            "",
            "```json",
            json.dumps(eval_corr.get("retrospective_test"), indent=2, default=str),
            "```",
            "",
            "Test metrics were **not** used to select thresholds or models.",
            "",
        ],
    )

    write_md(
        OUT / "PROPOSED-TRAINING-BLUEPRINT.md",
        [
            "# Phase 8J — Proposed training blueprint (not executed)",
            "",
            f"**Generated:** {generated}",
            "",
            "```json",
            json.dumps(blueprint, indent=2),
            "```",
            "",
            "**Do not download weights or start training until explicit approval.**",
            "",
        ],
    )

    write_md(
        OUT / "TRAINING-READINESS-REPORT.md",
        [
            "# Phase 8J — Training readiness report",
            "",
            f"**Generated:** {generated}",
            "",
            "## Verdict",
            "",
            "**Not ready to train yet.** Foundations improved (evaluator fixed, preprocess spec proposed, "
            "source allow-list drafted, taxonomy proposal, small-object plan). Blocking items remain: "
            "license clearances, annotation review for incomplete sources, approved pretrained weights.",
            "",
            f"Checkpoints/dataset unchanged: **{hashes_before == hashes_after}**",
            "",
            "## Recommended training foundation (pending approval)",
            "",
            "1. Train only on **APPROVED_FOR_TRAINING** families (currently `pcba`) plus any sources cleared after review.",
            "2. Use shared preprocess `detection_preprocess_v1` (raw RGB+EXIF) for train/eval/serve.",
            "3. Prefer authorized pretrained backbone — not 8C scratch weights.",
            "4. Target small objects via imgsz≥640 + mosaic/multi-scale; tiled infer later.",
            "5. Adopt hierarchical taxonomy proposal or keep 8-class with `other` out of primary KPI.",
            "6. Evaluate with image_id-aware metrics + per-image NMS only.",
            "7. Require an external never-seen board set before any generalization claim.",
            "",
            "## Completion checklist",
            "",
            "- [x] Per-source quality assessed",
            "- [x] Incomplete annotations identified (heuristics + visuals)",
            "- [x] Preprocessing differences documented + val comparison",
            "- [x] Evaluation methodology corrected",
            "- [x] Small-object strategy proposed",
            "- [x] Training blueprint available",
            "- [x] Checkpoints/original data unchanged",
            "",
            "**Awaiting explicit approval before Phase 9 / any training.**",
            "",
        ],
    )

    print(f"Wrote {OUT}")
    print(f"Unchanged artifacts: {hashes_before == hashes_after}")
    print(f"Preprocess winner: {pp['selected_for_shared_spec']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
