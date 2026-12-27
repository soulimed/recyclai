#!/usr/bin/env python3
"""Explicit YOLO training entrypoint — never started by the API automatically.

Usage:
  python scripts/vision_train.py --data ../data/vision/dataset.yaml --model yolov8n.yaml --epochs 5

Requires: pip install -r requirements-vision.txt (+ torch CPU/CUDA wheel)
Does not download .pt weights. Prefer architecture YAML (from-scratch) or an existing local .pt.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path


def _dataset_fingerprint(data_yaml: Path) -> dict:
    root = data_yaml.parent
    h = hashlib.sha256()
    stems: list[str] = []
    for split in ("train", "val", "test"):
        img_dir = root / split / "images"
        if not img_dir.exists():
            continue
        for img in sorted(img_dir.iterdir()):
            if img.is_file():
                stems.append(f"{split}/{img.name}:{img.stat().st_size}")
    payload = "\n".join(stems).encode("utf-8")
    h.update(payload)
    return {
        "algorithm": "sha256",
        "of": "split/image_name:size listing",
        "digest": h.hexdigest(),
        "file_count": len(stems),
    }


def _resolve_model_arg(model: str) -> str:
    """Refuse missing .pt; allow .yaml architecture (from-scratch, no weight download)."""
    path = Path(model)
    if path.suffix.lower() == ".pt":
        if not path.is_file():
            raise SystemExit(
                f"Local weight file not found: {path}. "
                "Provide an existing .pt path or use an architecture YAML (e.g. yolov8n.yaml). "
                "No silent download."
            )
        return str(path.resolve())
    if path.suffix.lower() in {".yaml", ".yml"}:
        if path.is_file():
            return str(path.resolve())
        # Ultralytics ships architecture YAMLs; name alone is OK if package provides it.
        return model
    # Bare names like "yolov8n" would trigger weight download — refuse.
    raise SystemExit(
        f"Unsupported --model '{model}'. Use a local .pt path or an architecture YAML "
        "(e.g. yolov8n.yaml). Bare names that download hub weights are refused."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Train YOLO on a local PCB dataset (explicit only)")
    parser.add_argument("--data", required=True, help="Path to dataset.yaml")
    parser.add_argument(
        "--model",
        default="yolov8n.yaml",
        help="Local .pt checkpoint OR architecture YAML (default: yolov8n.yaml from-scratch)",
    )
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--imgsz", type=int, default=320)
    parser.add_argument("--batch", type=int, default=2)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--lr0", type=float, default=0.01)
    parser.add_argument("--project", default="runs/vision")
    parser.add_argument("--name", default="pcb_train")
    parser.add_argument("--patience", type=int, default=20, help="Early stopping patience")
    parser.add_argument("--workers", type=int, default=0)
    parser.add_argument("--fraction", type=float, default=1.0, help="Fraction of train set (baseline <1)")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    # Block hub downloads for this process
    os.environ.setdefault("YOLO_OFFLINE", "1")

    data = Path(args.data)
    if not data.exists():
        raise SystemExit(f"dataset.yaml not found: {data}")

    if os.environ.get("RECYCLAI_REQUIRE_DATASET_GATES", "1") == "1":
        try:
            from app.modules.vision.dataset.quality_gates import evaluate_quality_gates

            root = data.parent if data.name == "dataset.yaml" else data
            gate = evaluate_quality_gates(root)
            if gate.get("overall_status") != "passed":
                raise SystemExit(
                    "Dataset quality gates BLOCKED — training refused. "
                    f"Failed: {gate.get('failed')}. "
                    "Set RECYCLAI_REQUIRE_DATASET_GATES=0 only with explicit operator override."
                )
        except ImportError:
            pass

    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise SystemExit("Install ultralytics first: pip install -r requirements-vision.txt") from exc

    model_spec = _resolve_model_arg(args.model)
    fingerprint = _dataset_fingerprint(data)

    # Ultralytics resolves relative `path:` against CWD; pin absolute dataset root.
    import yaml

    raw_cfg = yaml.safe_load(data.read_text(encoding="utf-8")) or {}
    raw_cfg["path"] = str(data.parent.resolve())
    train_yaml = data.parent / "dataset.train.yaml"
    train_yaml.write_text(yaml.safe_dump(raw_cfg, sort_keys=False), encoding="utf-8")

    model = YOLO(model_spec)
    results = model.train(
        data=str(train_yaml.resolve()),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        lr0=args.lr0,
        project=args.project,
        name=args.name,
        patience=args.patience,
        workers=args.workers,
        fraction=args.fraction,
        seed=args.seed,
        exist_ok=True,
        pretrained=False,
        plots=True,
    )

    out_dir = Path(args.project) / args.name
    out_dir.mkdir(parents=True, exist_ok=True)
    best = out_dir / "weights" / "best.pt"
    last = out_dir / "weights" / "last.pt"
    meta = {
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "data": str(data.resolve()),
        "model_init": model_spec,
        "initialization": "from_scratch_architecture_yaml" if str(model_spec).endswith((".yaml", ".yml")) else "local_checkpoint",
        "epochs_requested": args.epochs,
        "imgsz": args.imgsz,
        "batch": args.batch,
        "device": args.device,
        "lr0": args.lr0,
        "workers": args.workers,
        "fraction": args.fraction,
        "seed": args.seed,
        "dataset_fingerprint": fingerprint,
        "checkpoints": {
            "best": str(best) if best.is_file() else None,
            "last": str(last) if last.is_file() else None,
        },
        "policy": {
            "no_silent_weight_download": True,
            "yolo_offline": os.environ.get("YOLO_OFFLINE"),
            "pretrained": False,
        },
        "note": (
            "Baseline PCB detection training. Not chemical identification. "
            "Do not claim general real-world accuracy without held-out evaluation."
        ),
    }
    (out_dir / "recyclai_train_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps(meta, indent=2))
    print(f"Training finished. Artifacts under {out_dir}")
    if best.is_file():
        print(f"Set VISION_YOLO_WEIGHTS={best.resolve()}")
    _ = results


if __name__ == "__main__":
    main()
