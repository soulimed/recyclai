#!/usr/bin/env python3
"""Phase 7D real PCB evaluation gate — never invent weights, labels, or accuracy."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "qa-reports" / "phase7d"
VISION = ROOT / "data" / "vision"


def count_images(root: Path) -> int:
    n = 0
    for split in ("train", "val", "test", "images"):
        d = root / split / "images" if split != "images" else root / "images"
        if not d.exists():
            continue
        n += sum(1 for p in d.glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"})
    return n


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    images = count_images(VISION) if VISION.exists() else 0
    labels = 0
    for split in ("train", "val", "test"):
        d = VISION / split / "labels"
        if d.exists():
            labels += sum(1 for _ in d.glob("*.txt"))
    weights_env = ""
    try:
        import os
        from pathlib import Path as P

        weights_env = (os.environ.get("VISION_YOLO_WEIGHTS") or "").strip()
        weights_file = P(weights_env) if weights_env else None
        weights_ok = bool(weights_file and weights_file.is_file())
    except Exception:
        weights_ok = False

    missing = []
    if images == 0:
        missing.append("No labelled PCB images under data/vision/{train,val,test}/images")
    if labels == 0:
        missing.append("No YOLO label .txt files under data/vision/*/labels")
    if not weights_ok:
        missing.append("VISION_YOLO_WEIGHTS not set to an existing local .pt file (no silent download)")

    overall = "blocked" if missing else "ready_to_run"
    report = {
        "schema_version": "recyclai-real-pcb-eval-v1",
        "phase": "7d",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "overall_status": overall,
        "image_count": images,
        "label_file_count": labels,
        "weights_configured": weights_ok,
        "weights_path_set": bool(weights_env),
        "missing_prerequisites": missing,
        "accuracy_claims": None,
        "note": (
            "Real PCB precision/recall/mAP were NOT computed because prerequisites are missing. "
            "Synthetic fixture metrics from Phase 7C remain available under qa-reports/vision/."
        ),
        "reproducible_procedure": [
            "1. Obtain licensed PCB photographs and YOLO labels (class ids matching dataset.yaml).",
            "2. Place into data/vision/train|val|test/{images,labels}; keep same board in one split only.",
            "3. Optionally add boards.json mapping stem→board_id.",
            "4. Train or obtain a PCB-specific .pt locally; set VISION_YOLO_WEIGHTS to that path.",
            "5. python backend/scripts/vision_dataset_validate.py --root ../data/vision",
            "6. python backend/scripts/run_vision_evaluation.py  # extend to load real preds when weights exist",
            "7. Never commit private corpora or secrets without approval.",
        ],
    }
    path = OUT / "real-pcb-evaluation-latest.json"
    md = OUT / "real-pcb-evaluation-latest.md"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    lines = [
        "# Real PCB Evaluation — Phase 7D",
        "",
        f"**Generated:** {report['generated_at']}",
        f"**Overall:** `{overall}`",
        f"- images={images} labels={labels} weights_ok={weights_ok}",
        "",
        "## Missing prerequisites",
    ]
    for m in missing:
        lines.append(f"- {m}")
    lines.extend(["", "## Procedure", ""])
    for step in report["reproducible_procedure"]:
        lines.append(f"- {step}")
    lines.extend(["", report["note"], ""])
    md.write_text("\n".join(lines), encoding="utf-8")
    print(md.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
