"""Controlled local dataset import — never downloads, never fabricates labels."""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.modules.vision.dataset import ensure_dataset_layout, load_board_metadata

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def import_local_yolo_tree(
    source_root: Path,
    dest_root: Path,
    *,
    split: str = "train",
    board_id_prefix: str | None = None,
    dry_run: bool = False,
    license_record: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Copy paired image/label files from a local YOLO layout into dest_root/{split}.

    Expects source_root/images + source_root/labels OR source_root already as split folders.
    Does not invent labels for orphan images.
    """
    if split not in {"train", "val", "test"}:
        raise ValueError("split must be train|val|test")
    source_root = source_root.resolve()
    dest_root = dest_root.resolve()
    if not source_root.exists():
        raise FileNotFoundError(f"Source not found: {source_root}")

    ensure_dataset_layout(dest_root)

    src_images = source_root / "images"
    src_labels = source_root / "labels"
    if not src_images.exists():
        # allow flat: source_root/*.png with labels alongside
        src_images = source_root
        src_labels = source_root

    images = [p for p in src_images.glob("*") if p.suffix.lower() in IMAGE_EXTS]
    copied = 0
    skipped_no_label = 0
    board_updates: dict[str, str] = {}
    for img in images:
        lbl = src_labels / f"{img.stem}.txt"
        if not lbl.exists():
            skipped_no_label += 1
            continue
        dest_img = dest_root / split / "images" / img.name
        dest_lbl = dest_root / split / "labels" / f"{img.stem}.txt"
        if not dry_run:
            shutil.copy2(img, dest_img)
            shutil.copy2(lbl, dest_lbl)
        copied += 1
        if board_id_prefix:
            board_updates[img.stem] = f"{board_id_prefix}-{img.stem}"

    # Merge boards.json
    boards_path = dest_root / "boards.json"
    existing = load_board_metadata(dest_root)
    if board_updates and not dry_run:
        existing.update(board_updates)
        boards_path.write_text(
            json.dumps({"boards": existing, "updated_at": datetime.now(timezone.utc).isoformat()}, indent=2),
            encoding="utf-8",
        )

    # Append license/import ledger (never invent license text)
    ledger_path = dest_root / "IMPORT_LEDGER.json"
    ledger: list[dict[str, Any]] = []
    if ledger_path.exists():
        ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
        if not isinstance(ledger, list):
            ledger = []
    entry = {
        "imported_at": datetime.now(timezone.utc).isoformat(),
        "source_root": str(source_root),
        "split": split,
        "copied_pairs": copied,
        "skipped_no_label": skipped_no_label,
        "dry_run": dry_run,
        "license_record": license_record,
        "note": "Operator must ensure license permits this academic use before importing.",
    }
    if not dry_run:
        ledger.append(entry)
        ledger_path.write_text(json.dumps(ledger, indent=2), encoding="utf-8")

    return {
        "ok": True,
        "copied_pairs": copied,
        "skipped_no_label": skipped_no_label,
        "split": split,
        "dry_run": dry_run,
        "boards_updated": len(board_updates),
        "entry": entry,
    }
