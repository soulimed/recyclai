#!/usr/bin/env python3
"""Phase 8C small baseline train — from-scratch yolov8n.yaml, no silent .pt download."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
VISION = ROOT / "data" / "vision"
OUT = ROOT / "qa-reports" / "phase8c"
RUN_NAME = "pcb_baseline_8c"
PROJECT = ROOT / "runs" / "vision"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    os.environ["YOLO_OFFLINE"] = "1"
    os.environ["RECYCLAI_REQUIRE_DATASET_GATES"] = "1"

    # Low-memory CPU baseline (workstation had ~1–2 GB free at prep time)
    cmd = [
        str(BACKEND / ".venv" / "Scripts" / "python.exe"),
        str(BACKEND / "scripts" / "vision_train.py"),
        "--data",
        str(VISION / "dataset.yaml"),
        "--model",
        "yolov8n.yaml",
        "--epochs",
        "3",
        "--imgsz",
        "256",
        "--batch",
        "1",
        "--device",
        "cpu",
        "--workers",
        "0",
        "--fraction",
        "0.25",
        "--patience",
        "3",
        "--project",
        str(PROJECT),
        "--name",
        RUN_NAME,
        "--seed",
        "42",
    ]
    meta = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "command": cmd,
        "hardware": {"device": "cpu", "cuda": False},
        "note": "Small baseline: 25% train fraction, 3 epochs, imgsz 256, batch 1, from-scratch",
    }
    (OUT / "baseline-train-launch.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("Launching baseline train:", " ".join(cmd))
    proc = subprocess.run(cmd, cwd=str(BACKEND), env={**os.environ})
    if proc.returncode != 0:
        return proc.returncode

    run_dir = PROJECT / RUN_NAME
    best = run_dir / "weights" / "best.pt"
    weights_dir = VISION / "weights"
    weights_dir.mkdir(parents=True, exist_ok=True)
    if best.is_file():
        active = weights_dir / "active.pt"
        shutil.copy2(best, active)
        shutil.copy2(best, weights_dir / "pcb_baseline_8c_best.pt")
        registry = {
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "active": str(active.resolve()),
            "baseline_best": str((weights_dir / "pcb_baseline_8c_best.pt").resolve()),
            "run_dir": str(run_dir.resolve()),
            "initialization": "yolov8n.yaml from_scratch",
            "dataset": "kaggle-pcb-component-detection-consolidated-v1-remapped",
            "limitations": [
                "Baseline only (fraction=0.25, 3 epochs, CPU, imgsz=256)",
                "Not a general real-world PCB detector claim",
                "Upstream dataset licenses not fully cleared",
            ],
        }
        (VISION / "MODEL_REGISTRY.json").write_text(json.dumps(registry, indent=2), encoding="utf-8")
        (OUT / "model-registry-latest.json").write_text(json.dumps(registry, indent=2), encoding="utf-8")
        print("Activated weights:", active)
    else:
        print("WARNING: best.pt missing after train", best)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
