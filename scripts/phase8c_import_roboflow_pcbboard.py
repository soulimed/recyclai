#!/usr/bin/env python3
"""Import Roboflow Universe pcbboard/pcb-board-component v2 into data/vision.

Download is explicit and opt-in (requires ROBOFLOW_API_KEY or a local zip/folder).
Never fabricates labels. License: CC BY 4.0 (operator must confirm).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.modules.vision.dataset.quality_gates import evaluate_quality_gates  # noqa: E402
from app.modules.vision.dataset.roboflow_import import import_roboflow_yolo_export  # noqa: E402

DEST = ROOT / "data" / "vision"
DOWNLOAD_DIR = ROOT / "data" / "vision" / "_downloads" / "pcb-board-component-v2"
BACKUP_ROOT = ROOT / "data" / "vision" / "_backups"
SOURCE_URL = "https://universe.roboflow.com/pcbboard/pcb-board-component/dataset/2"


def _count_split_files(root: Path) -> int:
    n = 0
    for split in ("train", "val", "test"):
        for sub in ("images", "labels"):
            d = root / split / sub
            if d.exists():
                n += sum(1 for p in d.iterdir() if p.is_file())
    return n


def _backup_destination(dest: Path) -> Path | None:
    """Copy existing split files + provenance artifacts before destructive clear."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = BACKUP_ROOT / f"pre-clear-{stamp}"
    backup.mkdir(parents=True, exist_ok=True)
    copied = 0
    for name in ("train", "val", "test", "PROVENANCE.json", "boards.json", "IMPORT_LEDGER.json"):
        src = dest / name
        if not src.exists():
            continue
        target = backup / name
        if src.is_dir():
            shutil.copytree(src, target, dirs_exist_ok=True)
            copied += 1
        else:
            shutil.copy2(src, target)
            copied += 1
    if copied == 0:
        shutil.rmtree(backup, ignore_errors=True)
        return None
    (backup / "BACKUP_META.json").write_text(
        json.dumps(
            {
                "created_at": datetime.now(timezone.utc).isoformat(),
                "source": str(dest),
                "reason": "pre --clear-dest backup",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return backup


def _download_via_roboflow(api_key: str, out_dir: Path) -> Path:
    try:
        from roboflow import Roboflow
    except ImportError as exc:
        raise SystemExit(
            "roboflow package not installed. Run:\n"
            "  .\\backend\\.venv\\Scripts\\pip.exe install roboflow\n"
            "Or download the YOLOv8 zip from the Universe page and pass --zip / --export-dir."
        ) from exc

    out_dir.mkdir(parents=True, exist_ok=True)
    # Roboflow downloads into CWD; change into out_dir
    prev = Path.cwd()
    try:
        os.chdir(out_dir)
        rf = Roboflow(api_key=api_key)
        project = rf.workspace("pcbboard").project("pcb-board-component")
        version = project.version(2)
        dataset = version.download("yolov8")
        location = Path(dataset.location).resolve()
    finally:
        os.chdir(prev)
    return location


def _unzip(zip_path: Path, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(out_dir)
    return out_dir


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--i-reviewed-cc-by-4.0",
        action="store_true",
        dest="reviewed_license",
        help=(
            "Required operator attestation that you re-checked the Universe page license "
            "(CC BY 4.0). This flag alone does not prove the license."
        ),
    )
    parser.add_argument("--download", action="store_true", help="Download via Roboflow API (needs ROBOFLOW_API_KEY)")
    parser.add_argument("--zip", type=Path, default=None, help="Path to a locally downloaded YOLOv8 zip")
    parser.add_argument("--export-dir", type=Path, default=None, help="Already-extracted Roboflow YOLO folder")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--clear-dest",
        action="store_true",
        help="Clear existing train/val/test files before import (backs up first if any files exist)",
    )
    parser.add_argument(
        "--confirm-clear",
        action="store_true",
        help="Required together with --clear-dest when destination already has split files",
    )
    parser.add_argument("--skip-gates", action="store_true", help="Do not run quality gates after import")
    args = parser.parse_args()

    if not args.reviewed_license:
        print(
            "Refusing import without --i-reviewed-cc-by-4.0\n"
            f"Source: {SOURCE_URL}\n"
            "License published on Roboflow Universe: CC BY 4.0 — re-verify on the page; "
            "this flag is attestation, not legal proof."
        )
        return 1

    existing = _count_split_files(DEST)
    if args.clear_dest and existing > 0 and not args.confirm_clear:
        print(
            f"Refusing --clear-dest: destination already has {existing} split files under {DEST}.\n"
            "Inspect the tree, then re-run with --clear-dest --confirm-clear "
            "(a backup will be written under data/vision/_backups/)."
        )
        return 1
    if args.clear_dest and existing > 0:
        backup = _backup_destination(DEST)
        print(f"Backed up existing destination → {backup}")
    elif args.clear_dest and existing == 0:
        print("Destination split dirs are empty — no backup needed before clear.")

    export_dir: Path | None = args.export_dir
    if args.download:
        key = os.environ.get("ROBOFLOW_API_KEY", "").strip()
        if not key:
            print("ROBOFLOW_API_KEY is not set. Set it in this shell, or use --zip / --export-dir.")
            return 1
        print("Downloading pcbboard/pcb-board-component v2 (YOLOv8) via Roboflow API…")
        export_dir = _download_via_roboflow(key, DOWNLOAD_DIR)
        print(f"Downloaded to: {export_dir}")
    elif args.zip:
        print(f"Extracting {args.zip} …")
        export_dir = _unzip(args.zip.resolve(), DOWNLOAD_DIR / "from_zip")
    elif export_dir is None:
        print("Provide one of: --download | --zip PATH | --export-dir PATH")
        return 1

    license_record = {
        "license_name": "CC-BY-4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "source_name": "pcbboard/pcb-board-component v2",
        "source_url": SOURCE_URL,
        "license_as_published_on_source_page": "CC BY 4.0 (Roboflow Universe; re-verify at download time)",
        "operator_attestation": (
            "Operator passed --i-reviewed-cc-by-4.0 after reviewing the source page. "
            "Attestation is not legal proof; published license must still be confirmed on Universe."
        ),
    }
    result = import_roboflow_yolo_export(
        Path(export_dir),
        DEST,
        dry_run=args.dry_run,
        license_record=license_record,
        clear_dest_splits=args.clear_dest,
    )
    print(json.dumps(result, indent=2))

    if args.dry_run or args.skip_gates:
        return 0

    report = evaluate_quality_gates(DEST)
    out = ROOT / "qa-reports" / "phase8c"
    out.mkdir(parents=True, exist_ok=True)
    (out / "dataset-quality-latest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nQuality gates: {report['overall_status']}")
    if report["overall_status"] != "passed":
        print("Failed:", ", ".join(report.get("failed") or []))
        print("See qa-reports/phase8c/dataset-quality-latest.json")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
