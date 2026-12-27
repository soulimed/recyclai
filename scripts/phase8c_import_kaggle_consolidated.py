#!/usr/bin/env python3
"""Import operator-authorized Kaggle PCB Component Detection Consolidated Dataset.

Source ZIP is local-only (never downloaded by this script).
Aggregator card license: Apache 2.0 — upstream sources retain their own terms;
this import does NOT certify full upstream legal clearance.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.modules.vision.dataset.quality_gates import evaluate_quality_gates  # noqa: E402
from app.modules.vision.dataset.yolo_export_import import (  # noqa: E402
    board_id_from_kaggle_stem,
    import_yolo_export,
)

DEST = ROOT / "data" / "vision"
DOWNLOAD_DIR = ROOT / "data" / "vision" / "_downloads" / "kaggle-pcb-consolidated"
BACKUP_ROOT = ROOT / "data" / "vision" / "_backups"
SOURCE_URL = "https://www.kaggle.com/datasets/aryanstein/pcb-component-detection-consolidated-dataset/versions/1"
DEFAULT_ZIP = Path(r"C:\Users\MohamedSouli\Downloads\archive.zip")

UPSTREAM_SOURCES = [
    "pcb-oriented-detection (Kaggle yuyi1005)",
    "pcb-component-detection (Kuo / GTRI project site)",
    "FICS-PCB (Trust-Hub / research publication)",
    "PCB-Vision (Zenodo / arXiv)",
    "CompDetect (Roboflow Universe dataset-lmrsw)",
]


def _count_split_files(root: Path) -> int:
    n = 0
    for split in ("train", "val", "test"):
        for sub in ("images", "labels"):
            d = root / split / sub
            if d.exists():
                n += sum(1 for p in d.iterdir() if p.is_file())
    return n


def _backup_destination(dest: Path) -> Path | None:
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
                "reason": "pre --clear-dest backup (kaggle consolidated import)",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return backup


def _unzip(zip_path: Path, out_dir: Path) -> Path:
    marker = out_dir / "components_data_uncropped" / "data.yaml"
    if marker.exists():
        print(f"Using existing extract: {marker.parent}")
        return marker.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"Extracting {zip_path} → {out_dir} (large; may take several minutes)…")
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(out_dir)
    if marker.exists():
        return marker.parent
    # fallback: resolve nested
    from app.modules.vision.dataset.yolo_export_import import resolve_export_root

    return resolve_export_root(out_dir)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--zip",
        type=Path,
        default=DEFAULT_ZIP,
        help="Path to local Kaggle archive.zip",
    )
    parser.add_argument("--export-dir", type=Path, default=None, help="Already-extracted components_data_uncropped")
    parser.add_argument(
        "--i-authorize-kaggle-consolidated",
        action="store_true",
        dest="authorized",
        help="Required: operator authorizes this multi-source pack knowing upstream licenses need care",
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--clear-dest", action="store_true")
    parser.add_argument("--confirm-clear", action="store_true")
    parser.add_argument("--skip-gates", action="store_true")
    args = parser.parse_args()

    if not args.authorized:
        print(
            "Refusing import without --i-authorize-kaggle-consolidated.\n"
            f"Card: {SOURCE_URL}\n"
            "Aggregator license on Kaggle card: Apache 2.0. Upstream sources retain separate terms.\n"
            "This flag records operator authorization; it does NOT certify full legal clearance."
        )
        return 1

    existing = _count_split_files(DEST)
    if args.clear_dest and existing > 0 and not args.confirm_clear:
        print(
            f"Refusing --clear-dest: {existing} files already under {DEST}. "
            "Re-run with --clear-dest --confirm-clear (backup will be created)."
        )
        return 1
    if args.clear_dest and existing > 0:
        backup = _backup_destination(DEST)
        print(f"Backed up existing destination → {backup}")
    elif args.clear_dest:
        print("Destination split dirs empty — no backup needed.")

    if args.export_dir:
        export_dir = args.export_dir.resolve()
    else:
        zip_path = args.zip.resolve()
        if not zip_path.exists():
            print(f"ZIP not found: {zip_path}")
            return 1
        export_dir = _unzip(zip_path, DOWNLOAD_DIR)

    license_record = {
        "license_name": "Apache-2.0",
        "license_url": "https://www.apache.org/licenses/LICENSE-2.0",
        "license_scope": "as_stated_on_kaggle_dataset_card",
        "source_name": "PCB Component Detection Consolidated Dataset (aryanstein) v1",
        "source_url": SOURCE_URL,
        "upstream_sources": UPSTREAM_SOURCES,
        "compliance_claim": (
            "NOT claimed: full clearance of every upstream license. "
            "Operator authorized academic Phase 8C use of this local archive; "
            "upstream (esp. FICS-PCB, Kuo) must still be reviewed for redistribution/commercial use."
        ),
        "operator_attestation": "Operator passed --i-authorize-kaggle-consolidated",
    }
    provenance = {
        "schema_version": "recyclai-vision-provenance-v1",
        "dataset_version": "kaggle-pcb-component-detection-consolidated-v1",
        "title": "PCB Component Detection Consolidated Dataset",
        "license": "Apache-2.0 (Kaggle card); upstream licenses NOT fully cleared",
        "license_url": "https://www.apache.org/licenses/LICENSE-2.0",
        "rights_holder": "Aggregator: aryanstein / Kaggle; see upstream sources",
        "source_url": SOURCE_URL,
        "local_zip": str(args.zip.resolve()) if args.zip else None,
        "collection_method": (
            "Local import of operator-supplied Kaggle archive (components_data_uncropped). "
            "22-class YOLO labels remapped onto RECYCLAI 8-class ontology."
        ),
        "annotator": "Mixed upstream annotators (consolidated pack)",
        "annotation_tool": "Various (YOLO labels in pack)",
        "upstream_sources": UPSTREAM_SOURCES,
        "notes": (
            "Operator-authorized for RECYCLAI Phase 8C. "
            "Apache 2.0 applies to the aggregator packaging as stated on Kaggle — "
            "this does NOT prove every upstream corpus is Apache-licensed. "
            "FICS-PCB / Kuo / PCB-Vision / CompDetect retain their own access and license terms. "
            "Non-core classes (battery, LED, switch, …) collapsed to RECYCLAI 'other'. "
            "Board ids inferred from filenames; leakage across splits will BLOCK training if present. "
            "Do not claim general real-world PCB detection accuracy from this corpus alone."
        ),
        "restrictions": [
            "Do not redistribute the raw archive without reviewing each upstream license",
            "Do not claim full legal clearance of FICS-PCB / Kuo / other upstreams",
            "Keep the same board_id in only one of train/val/test",
            "Attribution: cite aggregator + relevant upstream papers/sources when publishing results",
        ],
    }

    result = import_yolo_export(
        export_dir,
        DEST,
        dry_run=args.dry_run,
        license_record=license_record,
        board_id_fn=lambda s: board_id_from_kaggle_stem(s, prefix="kaggle"),
        board_id_rule="Kaggle consolidated: 5-digit tile prefix / named board / PCBA_id / stem",
        write_provenance=True,
        clear_dest_splits=args.clear_dest,
        provenance=provenance,
        kind="kaggle_consolidated_yolo",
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
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
