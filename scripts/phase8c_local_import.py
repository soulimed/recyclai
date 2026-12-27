#!/usr/bin/env python3
"""Controlled local import into data/vision — never downloads datasets."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.modules.vision.dataset.local_import import import_local_yolo_tree  # noqa: E402

DEST = ROOT / "data" / "vision"


def main() -> int:
    parser = argparse.ArgumentParser(description="Import a local YOLO image/label tree into data/vision")
    parser.add_argument("--source", required=True, help="Local folder with images/ + labels/ (paired)")
    parser.add_argument("--split", default="train", choices=["train", "val", "test"])
    parser.add_argument("--board-prefix", default=None, help="Optional board_id prefix for boards.json")
    parser.add_argument("--license-name", default=None, help="License name as stated by the source (required for ledger)")
    parser.add_argument("--license-url", default=None)
    parser.add_argument("--source-name", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if not args.license_name and not args.dry_run:
        print("Refusing import without --license-name (record provenance). Use --dry-run to preview.")
        return 1

    license_record = {
        "license_name": args.license_name,
        "license_url": args.license_url,
        "source_name": args.source_name,
        "operator_attestation": "Operator confirms they reviewed the license before import.",
    }
    result = import_local_yolo_tree(
        Path(args.source),
        DEST,
        split=args.split,
        board_id_prefix=args.board_prefix,
        dry_run=args.dry_run,
        license_record=license_record,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
