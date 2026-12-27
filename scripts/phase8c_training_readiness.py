#!/usr/bin/env python3
"""Phase 8C vision training readiness — does not start training or download weights."""

from __future__ import annotations

import json
import os
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.modules.vision.dataset.quality_gates import evaluate_quality_gates  # noqa: E402

VISION = ROOT / "data" / "vision"
OUT = ROOT / "qa-reports" / "phase8c"


def _gpu_info() -> dict:
    info = {"cuda_available": False, "device_name": None, "torch": None}
    try:
        import torch

        info["torch"] = getattr(torch, "__version__", None)
        info["cuda_available"] = bool(torch.cuda.is_available())
        if info["cuda_available"]:
            info["device_name"] = torch.cuda.get_device_name(0)
    except Exception as exc:  # noqa: BLE001
        info["error"] = str(exc)
    return info


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    gates = evaluate_quality_gates(VISION)
    ultralytics_ok = False
    try:
        import ultralytics  # noqa: F401

        ultralytics_ok = True
        ultra_ver = getattr(__import__("ultralytics"), "__version__", "unknown")
    except Exception:
        ultra_ver = None

    weights = (os.environ.get("VISION_YOLO_WEIGHTS") or "").strip()
    active_default = VISION / "weights" / "active.pt"
    weights_ok = bool((weights and Path(weights).is_file()) or active_default.is_file())
    gpu = _gpu_info()

    # Supported architectures (documentation only)
    architectures = [
        {
            "name": "Ultralytics YOLO (v8+)",
            "weight_format": ".pt or architecture .yaml",
            "entry": "backend/scripts/vision_train.py",
            "config": "data/vision/dataset.yaml",
            "note": "Use yolov8n.yaml (from-scratch) or an existing local .pt. No silent hub .pt downloads.",
        }
    ]

    can_train = gates["overall_status"] == "passed" and ultralytics_ok
    overall = "ready" if can_train else "blocked"
    blockers = []
    if gates["overall_status"] != "passed":
        blockers.append("Dataset quality gates BLOCKED — see dataset-quality-latest.md")
    if not ultralytics_ok:
        blockers.append("ultralytics not installed (pip install -r backend/requirements-vision.txt)")
    if not weights_ok:
        blockers.append(
            "No local checkpoint yet (VISION_YOLO_WEIGHTS or data/vision/weights/active.pt) — "
            "optional for from-scratch train; needed for inference/eval"
        )

    report = {
        "schema_version": "recyclai-phase8c-training-readiness-v1",
        "phase": "8c",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "overall_status": overall,
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "ultralytics_installed": ultralytics_ok,
        "ultralytics_version": ultra_ver,
        "gpu": gpu,
        "architectures": architectures,
        "dataset_gates": gates["overall_status"],
        "dataset_failed_checks": gates.get("failed"),
        "weights_configured": weights_ok,
        "training_command_when_ready": (
            "python backend/scripts/vision_train.py "
            "--data ../data/vision/dataset.yaml --model <LOCAL_OR_ARCH> --device cpu"
        ),
        "blockers": blockers,
        "policy": {
            "no_silent_download": True,
            "no_train_if_gates_blocked": True,
            "training_not_started_by_this_script": True,
        },
    }
    (OUT / "training-readiness-latest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    lines = [
        "# Phase 8C Vision Training Readiness",
        "",
        f"**Generated:** {report['generated_at']}",
        f"**Overall:** `{overall}`",
        "",
        "## Blockers",
        "",
    ]
    if blockers:
        for b in blockers:
            lines.append(f"- {b}")
    else:
        lines.append("- none — operator may run vision_train.py explicitly")
    lines.extend(
        [
            "",
            "## Environment",
            "",
            f"- ultralytics: `{ultralytics_ok}` ({ultra_ver})",
            f"- cuda: `{gpu.get('cuda_available')}` ({gpu.get('device_name')})",
            f"- dataset gates: `{gates['overall_status']}`",
            "",
            "This script does **not** start training.",
            "",
        ]
    )
    (OUT / "training-readiness-latest.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
