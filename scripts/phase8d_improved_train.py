#!/usr/bin/env python3
"""Phase 8D improved train — warm-start from local 8C baseline; no hub download."""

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
OUT = ROOT / "qa-reports" / "phase8d"
RUN_NAME = "pcb_improved_8d"
PROJECT = ROOT / "runs" / "vision"
# Local Phase 8C checkpoint only (never hub)
INIT_PT = VISION / "weights" / "pcb_baseline_8c_best.pt"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    if not INIT_PT.is_file():
        print(f"Missing local init checkpoint: {INIT_PT}")
        return 1

    os.environ["YOLO_OFFLINE"] = "1"
    os.environ["RECYCLAI_REQUIRE_DATASET_GATES"] = "1"

    # Realistic CPU config (~2–3 GB free RAM observed): imgsz 416, batch 2, full data
    cmd = [
        str(BACKEND / ".venv" / "Scripts" / "python.exe"),
        str(BACKEND / "scripts" / "vision_train.py"),
        "--data",
        str(VISION / "dataset.yaml"),
        "--model",
        str(INIT_PT.resolve()),
        "--epochs",
        "30",
        "--imgsz",
        "416",
        "--batch",
        "2",
        "--device",
        "cpu",
        "--workers",
        "0",
        "--fraction",
        "1.0",
        "--patience",
        "10",
        "--lr0",
        "0.005",
        "--project",
        str(PROJECT),
        "--name",
        RUN_NAME,
        "--seed",
        "42",
    ]
    meta = {
        "phase": "8d",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "command": cmd,
        "init": str(INIT_PT),
        "init_policy": "local_phase8c_checkpoint_warm_start",
        "hardware": {"device": "cpu", "cuda": False, "note": "RAM constrained; batch=2 imgsz=416"},
        "compare_to": "pcb_baseline_8c",
    }
    (OUT / "improved-train-launch.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("Launching 8D improved train:", " ".join(cmd))
    proc = subprocess.run(cmd, cwd=str(BACKEND), env={**os.environ})
    if proc.returncode != 0:
        return proc.returncode

    run_dir = PROJECT / RUN_NAME
    best = run_dir / "weights" / "best.pt"
    if not best.is_file():
        print("best.pt missing", best)
        return 2

    # Archive improved candidate; do NOT overwrite active until eval proves better
    weights_dir = VISION / "weights"
    weights_dir.mkdir(parents=True, exist_ok=True)
    candidate = weights_dir / "pcb_improved_8d_best.pt"
    shutil.copy2(best, candidate)
    registry_path = VISION / "MODEL_REGISTRY.json"
    registry = {}
    if registry_path.exists():
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
    registry.update(
        {
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "phase8c_baseline_best": str((weights_dir / "pcb_baseline_8c_best.pt").resolve()),
            "phase8d_improved_candidate": str(candidate.resolve()),
            "active": registry.get("active"),
            "active_note": "active unchanged until held-out eval proves improvement",
            "run_dir_8d": str(run_dir.resolve()),
        }
    )
    registry_path.write_text(json.dumps(registry, indent=2), encoding="utf-8")
    (OUT / "model-registry-after-train.json").write_text(json.dumps(registry, indent=2), encoding="utf-8")
    print("Candidate saved:", candidate)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
