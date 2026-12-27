"""CLI: import CRM/SRM reference dataset into the database."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.db.session import SessionLocal  # noqa: E402
from app.modules.crm_srm.import_materials import import_materials  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Import RECYCLAI material reference dataset")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=None,
        help="Path to materials JSON (default: data/reference/materials_eu_2024_1252.json)",
    )
    args = parser.parse_args()
    db = SessionLocal()
    try:
        report = import_materials(db, dataset_path=args.dataset)
        print(report.as_dict())
        return 0 if not report.errors else 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
