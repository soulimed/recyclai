"""Repair board leakage and exact duplicate images — never fabricates labels."""

from __future__ import annotations

import shutil
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from app.modules.vision.dataset import _sha256, load_board_metadata

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def _iter_images(root: Path) -> list[tuple[str, Path]]:
    out: list[tuple[str, Path]] = []
    for split in ("train", "val", "test"):
        img_dir = root / split / "images"
        if not img_dir.exists():
            continue
        for img in img_dir.iterdir():
            if img.is_file() and img.suffix.lower() in IMAGE_EXTS:
                out.append((split, img))
    return out


def repair_board_splits(root: Path) -> dict[str, Any]:
    """Move all images of each board_id into a single split (majority vote)."""
    root = Path(root)
    boards = load_board_metadata(root)
    if not boards:
        return {"ok": False, "error": "No boards.json — cannot repair board splits"}

    by_board: dict[str, list[tuple[str, Path]]] = defaultdict(list)
    for split, img in _iter_images(root):
        board = boards.get(img.stem, img.stem)
        by_board[board].append((split, img))

    moved = 0
    assignments: dict[str, str] = {}
    for board, items in by_board.items():
        counts = Counter(split for split, _ in items)
        # Prefer train, then val, then test on ties
        target = sorted(counts.items(), key=lambda kv: (-kv[1], {"train": 0, "val": 1, "test": 2}.get(kv[0], 9)))[0][0]
        assignments[board] = target
        for split, img in items:
            if split == target:
                continue
            dest_img = root / target / "images" / img.name
            dest_lbl = root / target / "labels" / f"{img.stem}.txt"
            src_lbl = root / split / "labels" / f"{img.stem}.txt"
            dest_img.parent.mkdir(parents=True, exist_ok=True)
            dest_lbl.parent.mkdir(parents=True, exist_ok=True)
            if dest_img.exists():
                # Name collision — keep destination, drop source duplicate path
                img.unlink()
                if src_lbl.exists():
                    src_lbl.unlink()
            else:
                shutil.move(str(img), str(dest_img))
                if src_lbl.exists():
                    shutil.move(str(src_lbl), str(dest_lbl))
            moved += 1

    return {
        "ok": True,
        "boards": len(by_board),
        "moved_pairs": moved,
        "board_to_split": assignments,
    }


def remove_exact_duplicate_images(root: Path) -> dict[str, Any]:
    """Keep one image per SHA-256 digest; delete other copies + labels."""
    root = Path(root)
    by_hash: dict[str, list[tuple[str, Path]]] = defaultdict(list)
    for split, img in _iter_images(root):
        by_hash[_sha256(img)].append((split, img))

    removed = 0
    kept = 0
    groups_fixed = 0
    preference = {"train": 0, "val": 1, "test": 2}
    for digest, items in by_hash.items():
        if len(items) < 2:
            kept += 1
            continue
        groups_fixed += 1
        items_sorted = sorted(items, key=lambda it: (preference.get(it[0], 9), it[1].name))
        keep_split, keep_img = items_sorted[0]
        kept += 1
        for split, img in items_sorted[1:]:
            lbl = root / split / "labels" / f"{img.stem}.txt"
            img.unlink(missing_ok=True)
            if lbl.exists():
                lbl.unlink()
            removed += 1
        _ = (digest, keep_split, keep_img)

    return {
        "ok": True,
        "unique_images_kept": kept,
        "duplicate_groups_fixed": groups_fixed,
        "files_removed": removed,
    }
