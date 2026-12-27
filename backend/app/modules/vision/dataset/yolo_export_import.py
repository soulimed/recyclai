"""Import a local YOLO export (Roboflow / Kaggle / similar) into data/vision.

Never downloads. Never fabricates annotations.
"""

from __future__ import annotations

import json
import re
import shutil
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.modules.vision.dataset import ensure_dataset_layout, load_board_metadata
from app.modules.vision.dataset.class_remap import (
    RECYCLAI_NAMES,
    build_id_map,
    load_names_from_yaml,
    remap_label_text,
    remap_report,
)

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".JPG", ".JPEG", ".PNG"}

SPLIT_ALIASES = {
    "train": "train",
    "val": "val",
    "valid": "val",
    "validation": "val",
    "test": "test",
}

BoardIdFn = Callable[[str], str]


def board_id_from_roboflow_stem(stem: str, *, prefix: str = "rf") -> str:
    base = stem.split(".rf.")[0] if ".rf." in stem else stem
    return f"{prefix}-{base}"


def board_id_from_kaggle_stem(stem: str, *, prefix: str = "kaggle") -> str:
    """Infer board id from consolidated Kaggle-style names.

    - ``00001__1024__0___1648`` tiles → same board ``00001``
    - ``ArduinoMega_Bottom`` / ``Arty_Top`` → named board prefix
    - ``PCBA_101`` → that PCBA id
    - otherwise the full stem (one image ≈ one board id)
    """
    m = re.match(r"^(\d{5})__", stem)
    if m:
        return f"{prefix}-board-{m.group(1)}"
    m = re.match(r"^(ArduinoMega|Arty|HackRF)", stem, re.IGNORECASE)
    if m:
        return f"{prefix}-{m.group(1)}"
    m = re.match(r"^(PCBA_\d+)", stem, re.IGNORECASE)
    if m:
        return f"{prefix}-{m.group(1)}"
    base = re.sub(r"_(Top|Bottom|top|bottom)$", "", stem)
    return f"{prefix}-{base}"


# Back-compat alias used by older Roboflow helpers/tests
def board_id_from_stem(stem: str, *, prefix: str = "rf") -> str:
    return board_id_from_roboflow_stem(stem, prefix=prefix)


def find_data_yaml(export_root: Path) -> Path:
    for name in ("data.yaml", "dataset.yaml"):
        p = export_root / name
        if p.exists():
            return p
    for child in export_root.iterdir():
        if child.is_dir():
            for name in ("data.yaml", "dataset.yaml"):
                p = child / name
                if p.exists():
                    return p
    raise FileNotFoundError(f"No data.yaml under {export_root}")


def resolve_export_root(path: Path) -> Path:
    path = path.resolve()
    if (path / "data.yaml").exists() or (path / "train").exists():
        return path
    dirs = [p for p in path.iterdir() if p.is_dir() and not p.name.startswith(".")]
    if len(dirs) == 1 and ((dirs[0] / "data.yaml").exists() or (dirs[0] / "train").exists()):
        return dirs[0]
    return path


def discover_splits(export_root: Path) -> dict[str, Path]:
    found: dict[str, Path] = {}
    for child in export_root.iterdir():
        if not child.is_dir():
            continue
        key = SPLIT_ALIASES.get(child.name.lower())
        if key and (child / "images").exists():
            found[key] = child
    return found


def import_yolo_export(
    export_root: Path,
    dest_root: Path,
    *,
    dry_run: bool = False,
    license_record: dict[str, Any] | None = None,
    board_id_fn: BoardIdFn | None = None,
    board_id_rule: str = "filename stem",
    write_provenance: bool = True,
    clear_dest_splits: bool = False,
    provenance: dict[str, Any] | None = None,
    kind: str = "yolo_export",
) -> dict[str, Any]:
    """Copy remapped train/val/test pairs from a local YOLO tree."""
    export_root = resolve_export_root(Path(export_root))
    dest_root = Path(dest_root).resolve()
    ensure_dataset_layout(dest_root)
    id_fn = board_id_fn or (lambda s: board_id_from_roboflow_stem(s, prefix="board"))

    yaml_path = find_data_yaml(export_root)
    source_names = load_names_from_yaml(yaml_path)
    id_map = build_id_map(source_names)
    splits = discover_splits(export_root)
    if not splits:
        raise FileNotFoundError(
            f"No train/valid/test image folders under {export_root}."
        )

    if clear_dest_splits and not dry_run:
        for split in ("train", "val", "test"):
            for sub in ("images", "labels"):
                d = dest_root / split / sub
                if d.exists():
                    for f in d.iterdir():
                        if f.is_file():
                            f.unlink()

    total_copied = 0
    total_skipped = 0
    total_boxes = 0
    total_dropped_boxes = 0
    board_updates: dict[str, str] = {}
    per_split: dict[str, Any] = {}

    for split, split_dir in sorted(splits.items()):
        src_images = split_dir / "images"
        src_labels = split_dir / "labels"
        copied = 0
        skipped = 0
        boxes = 0
        dropped = 0
        for img in src_images.iterdir():
            if not img.is_file() or img.suffix.lower() not in {e.lower() for e in IMAGE_EXTS}:
                continue
            lbl = src_labels / f"{img.stem}.txt"
            if not lbl.exists():
                skipped += 1
                continue
            text = lbl.read_text(encoding="utf-8", errors="replace")
            new_text, kept, drop = remap_label_text(text, id_map)
            boxes += kept
            dropped += drop
            if kept == 0:
                skipped += 1
                continue
            dest_img = dest_root / split / "images" / img.name
            dest_lbl = dest_root / split / "labels" / f"{img.stem}.txt"
            if not dry_run:
                shutil.copy2(img, dest_img)
                dest_lbl.write_text(new_text, encoding="utf-8")
            copied += 1
            board_updates[img.stem] = id_fn(img.stem)
        per_split[split] = {
            "copied_pairs": copied,
            "skipped": skipped,
            "boxes_kept": boxes,
            "boxes_dropped": dropped,
            "source": str(split_dir),
        }
        total_copied += copied
        total_skipped += skipped
        total_boxes += boxes
        total_dropped_boxes += dropped

    boards_path = dest_root / "boards.json"
    existing = load_board_metadata(dest_root)
    if board_updates and not dry_run:
        if clear_dest_splits:
            existing = {}
        existing.update(board_updates)
        boards_path.write_text(
            json.dumps(
                {
                    "boards": existing,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                    "board_id_rule": board_id_rule,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    remap = remap_report(source_names, id_map)
    provenance_path = dest_root / "PROVENANCE.json"
    if provenance is None:
        provenance = {
            "schema_version": "recyclai-vision-provenance-v1",
            "dataset_version": "yolo-export",
            "title": "Imported YOLO export",
            "license": (license_record or {}).get("license_name"),
            "license_url": (license_record or {}).get("license_url"),
            "source_url": (license_record or {}).get("source_url"),
            "acquisition_date": datetime.now(timezone.utc).date().isoformat(),
            "board_count": len(set(board_updates.values())),
            "image_count": total_copied,
            "class_remap": remap,
            "recyclai_class_names": RECYCLAI_NAMES,
            "notes": "Operator-supplied local YOLO import. Do not claim license compliance beyond documented records.",
        }
    else:
        provenance = {
            **provenance,
            "board_count": len(set(board_updates.values())),
            "image_count": total_copied,
            "class_remap": remap,
            "recyclai_class_names": RECYCLAI_NAMES,
            "acquisition_date": provenance.get("acquisition_date")
            or datetime.now(timezone.utc).date().isoformat(),
        }

    if write_provenance and not dry_run:
        provenance_path.write_text(json.dumps(provenance, indent=2), encoding="utf-8")

    ledger_path = dest_root / "IMPORT_LEDGER.json"
    ledger: list[dict[str, Any]] = []
    if ledger_path.exists():
        try:
            ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
            if not isinstance(ledger, list):
                ledger = []
        except json.JSONDecodeError:
            ledger = []
    entry = {
        "imported_at": datetime.now(timezone.utc).isoformat(),
        "source_root": str(export_root),
        "source_yaml": str(yaml_path),
        "kind": kind,
        "copied_pairs": total_copied,
        "skipped": total_skipped,
        "boxes_kept": total_boxes,
        "boxes_dropped": total_dropped_boxes,
        "dry_run": dry_run,
        "license_record": license_record,
        "per_split": per_split,
        "unique_board_ids": len(set(board_updates.values())),
    }
    if not dry_run:
        ledger.append(entry)
        ledger_path.write_text(json.dumps(ledger, indent=2), encoding="utf-8")

    return {
        "ok": True,
        "dry_run": dry_run,
        "export_root": str(export_root),
        "copied_pairs": total_copied,
        "skipped": total_skipped,
        "boxes_kept": total_boxes,
        "boxes_dropped": total_dropped_boxes,
        "unique_board_ids": len(set(board_updates.values())),
        "per_split": per_split,
        "class_remap": remap,
        "entry": entry,
        "provenance_written": write_provenance and not dry_run,
    }
