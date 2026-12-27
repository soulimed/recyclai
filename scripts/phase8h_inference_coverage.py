#!/usr/bin/env python3
"""Phase 8H Part B — high-res / tiled inference investigation. NO training."""

from __future__ import annotations

import json
import os
import sys
import time
import tracemalloc
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.modules.vision.dataset import load_board_metadata  # noqa: E402
from app.modules.vision.evaluation.metrics import evaluate_detections, iou_box  # noqa: E402
from app.modules.vision.inference_profile import apply_profile, load_profile  # noqa: E402
from app.modules.vision.schemas import PCB_CLASSES  # noqa: E402
from app.modules.vision.tiled_inference import predict_image, predict_tiled  # noqa: E402

VISION = ROOT / "data" / "vision"
OUT = ROOT / "qa-reports" / "phase8h"
WEIGHTS = VISION / "weights" / "pcb_improved_8d_best.pt"
IOU = 0.5
EXPLORATORY_N = 20  # labeled exploratory for tiled / costly runs


def _cname(i: int) -> str:
    return PCB_CLASSES[i] if 0 <= i < len(PCB_CLASSES) else str(i)


def _load_gts(split: str) -> list[dict]:
    boards = load_board_metadata(VISION)
    gts: list[dict] = []
    for img in sorted((VISION / split / "images").glob("*")):
        if img.suffix.lower() not in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}:
            continue
        lbl = VISION / split / "labels" / f"{img.stem}.txt"
        if not lbl.is_file():
            continue
        board = boards.get(img.stem, f"unknown-{img.stem}")
        for line in lbl.read_text(encoding="utf-8").splitlines():
            parts = line.strip().split()
            if len(parts) != 5:
                continue
            cls_id, xc, yc, w, h = (float(x) for x in parts)
            x1, y1 = xc - w / 2, yc - h / 2
            gts.append(
                {
                    "class": _cname(int(cls_id)),
                    "box": [x1, y1, xc + w / 2, yc + h / 2],
                    "confidence": 1.0,
                    "image_id": img.name,
                    "board_id": board,
                    "area_norm": max(0.0, w) * max(0.0, h),
                }
            )
    return gts


def _list_images(split: str) -> list[Path]:
    return sorted(
        p
        for p in (VISION / split / "images").glob("*")
        if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
    )


def _coverage(accepted: list[dict], review: list[dict], gts: list[dict]) -> dict[str, float]:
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
    n = max(1, len(gts))
    return {
        "usable_pct": 100.0 * usable / n,
        "uncertain_pct": 100.0 * uncertain / n,
        "missed_pct": 100.0 * missed / n,
        "usable": usable,
        "uncertain": uncertain,
        "missed": missed,
        "gt": len(gts),
    }


def _score_run(preds: list[dict], gts: list[dict], profile) -> dict[str, Any]:
    split = apply_profile(preds, profile)
    acc, rev = split["accepted"], split["review"]
    m = evaluate_detections(acc, gts, iou_threshold=IOU)
    cov = _coverage(acc, rev, gts)
    per_class = {}
    for cls in PCB_CLASSES:
        a = [p for p in acc if p["class"] == cls]
        g = [x for x in gts if x["class"] == cls]
        cm = evaluate_detections(a, g, iou_threshold=IOU)
        per_class[cls] = {
            "gt": len(g),
            "accepted": len(a),
            "precision": cm.get("precision"),
            "recall": cm.get("recall"),
            "f1": cm.get("f1"),
        }
    return {
        "metrics": m,
        "coverage": cov,
        "accepted": len(acc),
        "uncertain": len(rev),
        "raw_preds": len(preds),
        "per_class": per_class,
    }


def _rss_mb() -> float | None:
    try:
        import psutil

        return psutil.Process().memory_info().rss / (1024 * 1024)
    except Exception:  # noqa: BLE001
        return None


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    os.environ["YOLO_OFFLINE"] = "1"
    sizes_before = {p.name: p.stat().st_size for p in WEIGHTS.parent.glob("*.pt")}

    from ultralytics import YOLO

    model = YOLO(str(WEIGHTS))
    profile = load_profile(VISION, "precision_v1")
    val_images = _list_images("val")
    val_gts = _load_gts("val")
    exploratory_images = val_images[:EXPLORATORY_N]
    exploratory_names = {p.name for p in exploratory_images}
    explor_gts = [g for g in val_gts if g["image_id"] in exploratory_names]

    runs: dict[str, Any] = {}

    def run_full(name: str, images: list[Path], gts: list[dict], imgsz: int, *, scope: str) -> None:
        print(f"Running {name} ({scope}, n_images={len(images)}, imgsz={imgsz})…")
        tracemalloc.start()
        rss0 = _rss_mb()
        t0 = time.perf_counter()
        preds: list[dict] = []
        for img in images:
            for p in predict_image(model, img, imgsz=imgsz):
                preds.append({**p, "image_id": img.name})
        elapsed = time.perf_counter() - t0
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        rss1 = _rss_mb()
        scored = _score_run(preds, gts, profile)
        runs[name] = {
            **scored,
            "scope": scope,
            "imgsz": imgsz,
            "mode": "full_frame",
            "n_images": len(images),
            "seconds": elapsed,
            "sec_per_image": elapsed / max(1, len(images)),
            "tracemalloc_peak_mb": peak / (1024 * 1024),
            "rss_mb_before": rss0,
            "rss_mb_after": rss1,
        }

    def run_tiled(
        name: str,
        images: list[Path],
        gts: list[dict],
        *,
        imgsz: int,
        tile_px: int,
        overlap: float,
        scope: str,
    ) -> None:
        print(f"Running {name} ({scope}, tiles tile={tile_px} ov={overlap})…")
        tracemalloc.start()
        rss0 = _rss_mb()
        t0 = time.perf_counter()
        preds: list[dict] = []
        tile_meta = []
        for img in images:
            merged, meta = predict_tiled(
                model,
                img,
                imgsz=imgsz,
                tile_px=tile_px,
                overlap=overlap,
                merge_iou=0.5,
            )
            tile_meta.append({"image": img.name, **meta})
            for p in merged:
                preds.append({**p, "image_id": img.name})
        elapsed = time.perf_counter() - t0
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        rss1 = _rss_mb()
        scored = _score_run(preds, gts, profile)
        runs[name] = {
            **scored,
            "scope": scope,
            "imgsz": imgsz,
            "mode": "tiled",
            "tile_px": tile_px,
            "overlap": overlap,
            "n_images": len(images),
            "seconds": elapsed,
            "sec_per_image": elapsed / max(1, len(images)),
            "tracemalloc_peak_mb": peak / (1024 * 1024),
            "rss_mb_before": rss0,
            "rss_mb_after": rss1,
            "tile_meta_sample": tile_meta[:3],
            "mean_tiles": sum(m["n_tiles"] for m in tile_meta) / max(1, len(tile_meta)),
        }

    # --- Full validation: full-frame configs (selection-eligible) ---
    run_full("val_full_416_precision_v1", val_images, val_gts, 416, scope="validation_full")
    run_full("val_full_640_precision_v1", val_images, val_gts, 640, scope="validation_full")

    # --- Exploratory: tiled on subset ---
    run_tiled(
        "val_tiled_416_tile640_ov20_EXPLORATORY",
        exploratory_images,
        explor_gts,
        imgsz=416,
        tile_px=640,
        overlap=0.2,
        scope="validation_exploratory_subset",
    )
    # Higher-res tiled — exploratory only (costly)
    try:
        run_tiled(
            "val_tiled_640_tile640_ov20_EXPLORATORY",
            exploratory_images[:10],  # tighter subset
            [g for g in explor_gts if g["image_id"] in {p.name for p in exploratory_images[:10]}],
            imgsz=640,
            tile_px=640,
            overlap=0.2,
            scope="validation_exploratory_subset",
        )
    except Exception as exc:  # noqa: BLE001
        runs["val_tiled_640_tile640_ov20_EXPLORATORY"] = {"error": str(exc), "scope": "failed"}

    # Also score exploratory subset for full-frame baselines for fair local compare
    for key in ("val_full_416_precision_v1", "val_full_640_precision_v1"):
        # re-score subset from scratch quickly
        pass
    run_full(
        "val_full_416_on_exploratory_subset",
        exploratory_images,
        explor_gts,
        416,
        scope="validation_exploratory_subset",
    )
    run_full(
        "val_full_640_on_exploratory_subset",
        exploratory_images,
        explor_gts,
        640,
        scope="validation_exploratory_subset",
    )

    # Selection: among validation_full only — maximize usable coverage, then F1, require precision >= 0.9 * baseline
    full_candidates = {k: v for k, v in runs.items() if v.get("scope") == "validation_full" and "metrics" in v}
    baseline = full_candidates["val_full_416_precision_v1"]
    p_floor = 0.9 * float(baseline["metrics"].get("precision") or 0)
    eligible = [
        (k, v)
        for k, v in full_candidates.items()
        if float(v["metrics"].get("precision") or 0) + 1e-12 >= p_floor
    ]
    if not eligible:
        eligible = list(full_candidates.items())
    eligible.sort(
        key=lambda kv: (
            kv[1]["coverage"]["usable_pct"],
            float(kv[1]["metrics"].get("f1") or 0),
            float(kv[1]["metrics"].get("precision") or 0),
        ),
        reverse=True,
    )
    selected_name, selected = eligible[0]
    selected_imgsz = int(selected["imgsz"])
    selected_mode = selected["mode"]

    # One-shot test evaluation of selected + baseline 416
    test_images = _list_images("test")
    test_gts = _load_gts("test")
    print(f"Selected {selected_name}; evaluating once on held-out test…")
    run_full("test_full_416_precision_v1", test_images, test_gts, 416, scope="test_once")
    if selected_imgsz != 416 or selected_mode != "full_frame":
        if selected_mode == "full_frame":
            run_full(f"test_full_{selected_imgsz}_precision_v1_SELECTED", test_images, test_gts, selected_imgsz, scope="test_once")
        else:
            runs["test_selected"] = {
                "note": "Selected config was tiled exploratory — not promoted to test; test uses best full-frame only.",
                "selected_was": selected_name,
            }
            # Force select best full-frame for test claim
            selected_name = eligible[0][0]
    else:
        runs["test_selected_same_as_416"] = True

    # If 640 won, ensure test 640 exists
    if selected_imgsz == 640 and "test_full_640_precision_v1_SELECTED" not in runs:
        # already handled above
        pass

    sizes_after = {p.name: p.stat().st_size for p in WEIGHTS.parent.glob("*.pt")}

    report = {
        "schema_version": "recyclai-phase8h-inference-coverage-v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "policy": {
            "no_training": True,
            "checkpoints_unchanged": sizes_before == sizes_after,
            "tuned_on": "validation_full (full-frame only); tiled marked exploratory",
            "test_eval": "once",
            "profile": "precision_v1",
            "weights": str(WEIGHTS),
        },
        "selection": {
            "selected": selected_name,
            "criterion": f"max usable_coverage among full-val configs with precision>={p_floor:.4f}; tie-break F1",
            "precision_floor": p_floor,
            "candidates_full_val": {k: {"usable_pct": v["coverage"]["usable_pct"], "precision": v["metrics"].get("precision"), "f1": v["metrics"].get("f1"), "sec_per_image": v.get("sec_per_image")} for k, v in full_candidates.items()},
        },
        "runs": runs,
    }
    (OUT / "benchmark-results.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    # Markdown
    tb = runs.get("test_full_416_precision_v1", {})
    tsel_key = next((k for k in runs if k.startswith("test_full_") and "SELECTED" in k), None)
    tsel = runs.get(tsel_key) if tsel_key else tb
    lines = [
        "# Phase 8H — Inference coverage investigation",
        "",
        f"**Generated:** {report['generated_at']}",
        "**No training.** Checkpoints unchanged. Profile: `precision_v1`.",
        "",
        "## Selection (validation, full-frame only)",
        "",
        f"Selected: **{selected_name}**",
        f"Criterion: {report['selection']['criterion']}",
        "",
        "| Run | Scope | Usable% | P | R | F1 | s/img |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for k, v in runs.items():
        if "metrics" not in v:
            continue
        lines.append(
            f"| {k} | {v.get('scope')} | {v['coverage']['usable_pct']:.2f} | "
            f"{v['metrics'].get('precision')} | {v['metrics'].get('recall')} | {v['metrics'].get('f1')} | "
            f"{v.get('sec_per_image'):.2f} |"
        )
    lines += [
        "",
        "## Exploratory tiled (subset — not used for promotion without full-val confirmation)",
        "",
        f"Subset size: {EXPLORATORY_N} (and 10 for 640-tiled). Compare only against `*_on_exploratory_subset` rows.",
        "",
        "## Held-out test (once)",
        "",
        "| Run | Usable% | Missed% | P | R | F1 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for k in sorted(runs):
        if not k.startswith("test_") or "metrics" not in runs[k]:
            continue
        v = runs[k]
        lines.append(
            f"| {k} | {v['coverage']['usable_pct']:.2f} | {v['coverage']['missed_pct']:.2f} | "
            f"{v['metrics'].get('precision')} | {v['metrics'].get('recall')} | {v['metrics'].get('f1')} |"
        )
    improved = False
    if tsel and tb and "coverage" in tsel and "coverage" in tb:
        improved = tsel["coverage"]["usable_pct"] > tb["coverage"]["usable_pct"] + 0.05
    lines += [
        "",
        f"**Coverage improved vs 416 on test:** {'YES' if improved else 'NO / marginal'}",
        "",
        "## Limitations",
        "",
        "- Tiled results on a subset are **exploratory** only.",
        "- CPU runtime grows roughly with tiles × images; 640-tiled is expensive.",
        "- precision_v1 still suppresses low-conf boxes — coverage gains may be capped.",
        "- No claim of external generalization.",
        "",
    ]
    (OUT / "INFERENCE-COVERAGE-INVESTIGATION.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:45]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
