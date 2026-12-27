#!/usr/bin/env python3
"""Compare Phase 8D candidate vs 8C baseline on held-out test; promote only if better."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "qa-reports" / "phase8d"
VISION = ROOT / "data" / "vision"
BASELINE = VISION / "weights" / "pcb_baseline_8c_best.pt"
CANDIDATE = VISION / "weights" / "pcb_improved_8d_best.pt"
ACTIVE = VISION / "weights" / "active.pt"
PY = ROOT / "backend" / ".venv" / "Scripts" / "python.exe"
EVAL = ROOT / "scripts" / "phase8c_evaluate_checkpoint.py"


def _run_eval(weights: Path, tag: str) -> dict:
    os.environ["YOLO_OFFLINE"] = "1"
    tmp_out = OUT / f"eval-{tag}.json"
    # phase8c_evaluate writes baseline-eval-latest; copy after each run
    proc = subprocess.run(
        [str(PY), str(EVAL), str(weights)],
        cwd=str(ROOT),
        env={**os.environ},
        capture_output=True,
        text=True,
    )
    latest = ROOT / "qa-reports" / "phase8c" / "baseline-eval-latest.json"
    if not latest.exists():
        raise SystemExit(f"Eval failed for {tag}: {proc.stderr[-2000:]}")
    data = json.loads(latest.read_text(encoding="utf-8"))
    shutil.copy2(latest, tmp_out)
    return data


def _map50(report: dict) -> float:
    ultra = report.get("ultralytics_test_split") or {}
    if isinstance(ultra.get("map50"), (int, float)):
        return float(ultra["map50"])
    box = report.get("box_metrics_iou50") or {}
    return float(box.get("mAP50") or 0.0)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    if not BASELINE.is_file() or not CANDIDATE.is_file():
        print("Need both baseline and candidate checkpoints")
        return 1

    print("Evaluating baseline…")
    base_rep = _run_eval(BASELINE, "baseline8c")
    print("Evaluating 8D candidate…")
    cand_rep = _run_eval(CANDIDATE, "improved8d")

    base_m = _map50(base_rep)
    cand_m = _map50(cand_rep)
    improved = cand_m > base_m + 1e-9

    comparison = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "baseline_weights": str(BASELINE),
        "candidate_weights": str(CANDIDATE),
        "baseline_map50": base_m,
        "candidate_map50": cand_m,
        "baseline_ultralytics": base_rep.get("ultralytics_test_split"),
        "candidate_ultralytics": cand_rep.get("ultralytics_test_split"),
        "baseline_box_metrics": base_rep.get("box_metrics_iou50"),
        "candidate_box_metrics": cand_rep.get("box_metrics_iou50"),
        "promoted": False,
        "decision": "",
    }

    if improved:
        shutil.copy2(CANDIDATE, ACTIVE)
        comparison["promoted"] = True
        comparison["decision"] = (
            f"Promoted candidate to active.pt (test mAP50 {cand_m:.6f} > baseline {base_m:.6f})"
        )
        reg_path = VISION / "MODEL_REGISTRY.json"
        reg = json.loads(reg_path.read_text(encoding="utf-8")) if reg_path.exists() else {}
        reg.update(
            {
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "active": str(ACTIVE.resolve()),
                "active_source": "pcb_improved_8d_best.pt",
                "phase8c_baseline_best": str(BASELINE.resolve()),
                "promotion": comparison["decision"],
            }
        )
        reg_path.write_text(json.dumps(reg, indent=2), encoding="utf-8")
    else:
        comparison["decision"] = (
            f"Kept Phase 8C active checkpoint (candidate mAP50 {cand_m:.6f} "
            f"did not beat baseline {base_m:.6f})"
        )

    (OUT / "comparison-latest.json").write_text(json.dumps(comparison, indent=2), encoding="utf-8")
    lines = [
        "# Phase 8D — Held-out comparison",
        "",
        f"**Generated:** {comparison['generated_at']}",
        "",
        f"| Model | test mAP50 |",
        f"|---|---|",
        f"| Phase 8C baseline | {base_m:.6f} |",
        f"| Phase 8D candidate | {cand_m:.6f} |",
        "",
        f"**Decision:** {comparison['decision']}",
        "",
        "Baseline checkpoint retained at `data/vision/weights/pcb_baseline_8c_best.pt`.",
        "",
    ]
    (OUT / "comparison-latest.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
