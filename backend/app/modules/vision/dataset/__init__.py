"""YOLO dataset validation, statistics, and split helpers."""

from __future__ import annotations

import hashlib
import random
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

from app.modules.vision.schemas import PCB_CLASSES

DATASET_VERSION = "vision-dataset-v0"


def default_dataset_root(root: str | Path) -> Path:
    return Path(root)


def ensure_dataset_layout(root: Path) -> dict[str, Path]:
    paths = {
        "root": root,
        "images": root / "images",
        "labels": root / "labels",
        "train_images": root / "train" / "images",
        "train_labels": root / "train" / "labels",
        "val_images": root / "val" / "images",
        "val_labels": root / "val" / "labels",
        "test_images": root / "test" / "images",
        "test_labels": root / "test" / "labels",
    }
    for path in paths.values():
        path.mkdir(parents=True, exist_ok=True)
    yaml_path = root / "dataset.yaml"
    if not yaml_path.exists():
        payload = {
            "path": str(root.resolve()),
            "train": "train/images",
            "val": "val/images",
            "test": "test/images",
            "names": {i: name for i, name in enumerate(PCB_CLASSES)},
            "nc": len(PCB_CLASSES),
            "version": DATASET_VERSION,
            "note": "Do not commit large datasets without approval. Check image licensing.",
        }
        yaml_path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
    readme = root / "README.md"
    if not readme.exists():
        readme.write_text(
            "# Vision dataset\n\n"
            "YOLO layout for PCB component detection.\n\n"
            "- Do not commit large binaries without approval.\n"
            "- Verify licensing before adding photos.\n"
            "- Avoid train/test leakage from the same physical board.\n"
            f"- Dataset version: `{DATASET_VERSION}`\n",
            encoding="utf-8",
        )
    return paths


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def validate_dataset(root: Path) -> dict[str, Any]:
    ensure_dataset_layout(root)
    issues: list[str] = []
    pairs = 0
    orphan_images = 0
    orphan_labels = 0
    class_counts: Counter[int] = Counter()
    hashes: dict[str, list[str]] = {}

    for split in ("train", "val", "test"):
        img_dir = root / split / "images"
        lbl_dir = root / split / "labels"
        images = {p.stem: p for p in img_dir.glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}}
        labels = {p.stem: p for p in lbl_dir.glob("*.txt")}
        for stem, img in images.items():
            digest = _sha256(img)
            hashes.setdefault(digest, []).append(f"{split}/{img.name}")
            if stem not in labels:
                orphan_images += 1
                issues.append(f"Missing label for {split}/images/{img.name}")
            else:
                pairs += 1
                for line in labels[stem].read_text(encoding="utf-8").splitlines():
                    parts = line.strip().split()
                    if not parts:
                        continue
                    try:
                        cls_id = int(float(parts[0]))
                        class_counts[cls_id] += 1
                        if len(parts) != 5:
                            issues.append(f"Bad YOLO row in {labels[stem]}: {line}")
                    except ValueError:
                        issues.append(f"Non-integer class in {labels[stem]}: {line}")
        for stem, lbl in labels.items():
            if stem not in images:
                orphan_labels += 1
                issues.append(f"Missing image for {split}/labels/{lbl.name}")

    duplicates = {h: names for h, names in hashes.items() if len(names) > 1}
    return {
        "dataset_version": DATASET_VERSION,
        "valid": len(issues) == 0,
        "paired_samples": pairs,
        "orphan_images": orphan_images,
        "orphan_labels": orphan_labels,
        "class_distribution": {
            PCB_CLASSES[i] if i < len(PCB_CLASSES) else str(i): count for i, count in sorted(class_counts.items())
        },
        "duplicate_image_groups": list(duplicates.values()),
        "issues": issues,
        "warning": (
            "Avoid putting multiple photos of the same physical board into both train and test."
        ),
    }


def load_board_metadata(root: Path) -> dict[str, str]:
    """Optional board-aware mapping: stem → board_id from boards.json / boards.yaml."""
    for name in ("boards.json", "boards.yaml", "board_groups.yaml"):
        path = root / name
        if not path.exists():
            continue
        if path.suffix == ".json":
            import json

            data = json.loads(path.read_text(encoding="utf-8"))
        else:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if isinstance(data, dict) and "boards" in data:
            data = data["boards"]
        if isinstance(data, dict):
            return {str(k): str(v) for k, v in data.items()}
    return {}


def near_duplicate_groups(root: Path, *, max_bytes_compare: int = 4096) -> list[list[str]]:
    """Cheap near-duplicate heuristic: same size + identical first N bytes.

    Complements exact SHA-256 duplicate groups. Not a perceptual hash.
    """
    buckets: dict[tuple[int, str], list[str]] = {}
    for split in ("train", "val", "test", "images"):
        img_dir = root / split if split == "images" else root / split / "images"
        if not img_dir.exists():
            continue
        for img in img_dir.glob("*"):
            if img.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}:
                continue
            size = img.stat().st_size
            with img.open("rb") as handle:
                head = handle.read(max_bytes_compare)
            key = (size, hashlib.sha256(head).hexdigest())
            label = f"{split}/{img.name}" if split != "images" else f"images/{img.name}"
            buckets.setdefault(key, []).append(label)
    return [names for names in buckets.values() if len(names) > 1]


def validate_board_splits(root: Path, board_groups: dict[str, str] | None = None) -> dict[str, Any]:
    """Detect train/test leakage when the same board_id appears in multiple splits."""
    groups = board_groups or load_board_metadata(root)
    if not groups:
        return {
            "checked": False,
            "leakage": [],
            "note": "No board metadata (boards.json) — board-aware leakage not verified.",
        }
    board_to_splits: dict[str, set[str]] = {}
    for split in ("train", "val", "test"):
        img_dir = root / split / "images"
        for img in img_dir.glob("*"):
            if img.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}:
                continue
            board = groups.get(img.stem)
            if board:
                board_to_splits.setdefault(board, set()).add(split)
    leakage = [
        {"board_id": board, "splits": sorted(splits)}
        for board, splits in board_to_splits.items()
        if len(splits) > 1
    ]
    return {
        "checked": True,
        "boards_mapped": len(set(groups.values())),
        "leakage": leakage,
        "valid": len(leakage) == 0,
        "note": "Same physical board must not appear in more than one split.",
    }


def load_provenance(root: Path) -> dict[str, Any]:
    """Load optional provenance/licensing metadata (never invent licensing claims)."""
    import json

    for name in ("PROVENANCE.json", "provenance.json", "licensing.json"):
        path = root / name
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            return {"present": True, "path": name, "data": data}
    return {
        "present": False,
        "path": None,
        "data": None,
        "note": "No PROVENANCE.json — real-world corpora require licensing + provenance before accuracy claims.",
    }


def annotation_integrity(root: Path) -> dict[str, Any]:
    """Validate YOLO rows: class id range, normalized bbox in [0,1], non-empty labels for pairs."""
    issues: list[str] = []
    boxes = 0
    for split in ("train", "val", "test"):
        img_dir = root / split / "images"
        lbl_dir = root / split / "labels"
        images = {p.stem for p in img_dir.glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}}
        for lbl in lbl_dir.glob("*.txt"):
            if lbl.stem not in images:
                continue
            lines = [ln.strip() for ln in lbl.read_text(encoding="utf-8").splitlines() if ln.strip()]
            if not lines:
                issues.append(f"Empty label file: {split}/labels/{lbl.name}")
            for line in lines:
                parts = line.split()
                if len(parts) != 5:
                    issues.append(f"Expected 5 YOLO fields in {split}/labels/{lbl.name}: {line}")
                    continue
                try:
                    cls_id = int(float(parts[0]))
                    coords = [float(x) for x in parts[1:]]
                except ValueError:
                    issues.append(f"Non-numeric YOLO row in {split}/labels/{lbl.name}: {line}")
                    continue
                if cls_id < 0 or cls_id >= len(PCB_CLASSES):
                    issues.append(f"Class id {cls_id} out of range in {split}/labels/{lbl.name}")
                if any(c < 0.0 or c > 1.0 for c in coords):
                    issues.append(f"BBox out of [0,1] in {split}/labels/{lbl.name}: {line}")
                boxes += 1
    return {
        "valid": len(issues) == 0,
        "box_count": boxes,
        "issues": issues,
        "fabricated_annotations": False,
        "note": "Integrity check only — does not create labels.",
    }


def dataset_statistics(root: Path) -> dict[str, Any]:
    report = validate_dataset(root)
    yaml_path = root / "dataset.yaml"
    meta = {}
    if yaml_path.exists():
        meta = yaml.safe_load(yaml_path.read_text(encoding="utf-8")) or {}
    board_report = validate_board_splits(root)
    near_dups = near_duplicate_groups(root)
    provenance = load_provenance(root)
    integrity = annotation_integrity(root)
    paired = int(report.get("paired_samples", 0) or 0)
    real_world_ready = (
        paired > 0
        and board_report.get("checked") is True
        and board_report.get("valid", False)
        and integrity.get("valid", False)
        and provenance.get("present", False)
    )
    return {
        **report,
        "dataset_yaml": meta,
        "splits": {
            split: {
                "images": len(
                    [
                        p
                        for p in (root / split / "images").glob("*")
                        if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
                    ]
                ),
                "labels": len(list((root / split / "labels").glob("*.txt"))),
            }
            for split in ("train", "val", "test")
        },
        "board_split_validation": board_report,
        "near_duplicate_groups": near_dups,
        "provenance": provenance,
        "annotation_integrity": integrity,
        "labelled_sample_count": paired,
        "accuracy_claim_allowed": paired > 0 and integrity.get("valid", False),
        "real_world_evaluation_ready": real_world_ready,
        "data_class": "real_labelled" if paired > 0 else "empty_or_unlabelled",
        "synthetic_fixtures_separate": True,
    }


def split_dataset(
    root: Path,
    *,
    train_ratio: float = 0.7,
    val_ratio: float = 0.2,
    seed: int = 42,
    board_groups: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Split flat images/labels into train/val/test.

    If board_groups maps stem→board_id, all images of a board stay in one split (anti-leakage).
    """
    ensure_dataset_layout(root)
    src_images = root / "images"
    src_labels = root / "labels"
    stems = sorted({p.stem for p in src_images.glob("*") if p.is_file()})
    rng = random.Random(seed)

    if board_groups:
        boards: dict[str, list[str]] = {}
        for stem in stems:
            boards.setdefault(board_groups.get(stem, stem), []).append(stem)
        board_ids = list(boards.keys())
        rng.shuffle(board_ids)
        n = len(board_ids)
        n_train = int(n * train_ratio)
        n_val = int(n * val_ratio)
        assign = {}
        for i, board in enumerate(board_ids):
            split = "train" if i < n_train else "val" if i < n_train + n_val else "test"
            for stem in boards[board]:
                assign[stem] = split
    else:
        rng.shuffle(stems)
        n = len(stems)
        n_train = int(n * train_ratio)
        n_val = int(n * val_ratio)
        assign = {}
        for i, stem in enumerate(stems):
            assign[stem] = "train" if i < n_train else "val" if i < n_train + n_val else "test"

    counts = Counter(assign.values())
    for stem, split in assign.items():
        for folder, src_dir in (("images", src_images), ("labels", src_labels)):
            matches = list(src_dir.glob(f"{stem}.*"))
            for src in matches:
                dest = root / split / folder / src.name
                if src.exists():
                    shutil.copy2(src, dest)
    return {"assigned": len(assign), "counts": dict(counts), "seed": seed}
