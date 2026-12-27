"""Phase 8C dataset quality gates — never fabricate annotations or images."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.modules.vision.dataset import (
    dataset_statistics,
    load_board_metadata,
    load_provenance,
)

# Minimum requirements for training / real-world evaluation readiness.
# Conservative academic defaults — raise later with operator approval.
DEFAULT_GATES: dict[str, Any] = {
    "min_paired_samples": 50,
    "min_unique_boards": 5,
    "min_annotated_boxes": 100,
    "min_classes_with_boxes": 3,
    "require_provenance": True,
    "require_board_metadata": True,
    "require_board_split_valid": True,
    "require_annotation_integrity": True,
    "max_duplicate_groups": 0,
    "require_train_and_test": True,
}


def evaluate_quality_gates(
    root: Path,
    *,
    gates: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute dataset stats and compare against minimum gates.

    Returns overall_status: passed | blocked
    """
    cfg = {**DEFAULT_GATES, **(gates or {})}
    stats = dataset_statistics(root)
    boards = load_board_metadata(root)
    provenance = load_provenance(root)
    board_report = stats.get("board_split_validation") or {}
    integrity = stats.get("annotation_integrity") or {}
    class_dist = stats.get("class_distribution") or {}
    classes_with_boxes = sum(1 for _k, v in class_dist.items() if int(v or 0) > 0)
    splits = stats.get("splits") or {}
    train_n = int((splits.get("train") or {}).get("images") or 0)
    test_n = int((splits.get("test") or {}).get("images") or 0)
    unique_boards = len(set(boards.values())) if boards else 0
    dup_groups = len(stats.get("duplicate_image_groups") or [])
    box_count = int((integrity.get("box_count") if integrity else 0) or 0)
    paired = int(stats.get("labelled_sample_count") or 0)

    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: Any, required: bool = True) -> None:
        checks.append({"name": name, "ok": ok, "required": required, "detail": detail})

    add("paired_samples", paired >= int(cfg["min_paired_samples"]), {"value": paired, "min": cfg["min_paired_samples"]})
    add(
        "unique_boards",
        unique_boards >= int(cfg["min_unique_boards"]),
        {"value": unique_boards, "min": cfg["min_unique_boards"]},
    )
    add(
        "annotated_boxes",
        box_count >= int(cfg["min_annotated_boxes"]),
        {"value": box_count, "min": cfg["min_annotated_boxes"]},
    )
    add(
        "classes_with_boxes",
        classes_with_boxes >= int(cfg["min_classes_with_boxes"]),
        {"value": classes_with_boxes, "min": cfg["min_classes_with_boxes"]},
    )
    if cfg["require_provenance"]:
        add("provenance", bool(provenance.get("present")), provenance)
    if cfg["require_board_metadata"]:
        add("board_metadata", bool(boards), {"mapped_stems": len(boards)})
    if cfg["require_board_split_valid"]:
        add(
            "board_split_no_leakage",
            bool(board_report.get("checked")) and bool(board_report.get("valid", False)),
            board_report,
        )
    if cfg["require_annotation_integrity"]:
        add("annotation_integrity", bool(integrity.get("valid")), integrity)
    add(
        "duplicate_image_groups",
        dup_groups <= int(cfg["max_duplicate_groups"]),
        {"value": dup_groups, "max": cfg["max_duplicate_groups"]},
    )
    if cfg["require_train_and_test"]:
        add(
            "train_and_test_nonempty",
            train_n > 0 and test_n > 0,
            {"train_images": train_n, "test_images": test_n},
        )

    failed = [c for c in checks if c["required"] and not c["ok"]]
    overall = "passed" if not failed else "blocked"
    return {
        "schema_version": "recyclai-dataset-quality-gates-v1",
        "overall_status": overall,
        "gates": cfg,
        "checks": checks,
        "failed": [c["name"] for c in failed],
        "statistics": {
            "paired_samples": paired,
            "unique_boards": unique_boards,
            "annotated_boxes": box_count,
            "class_distribution": class_dist,
            "classes_with_boxes": classes_with_boxes,
            "splits": splits,
            "duplicate_image_groups": dup_groups,
            "near_duplicate_groups": len(stats.get("near_duplicate_groups") or []),
            "data_class": stats.get("data_class"),
            "provenance_present": bool(provenance.get("present")),
            "invalid_annotation_issues": len((integrity or {}).get("issues") or []),
        },
        "note": (
            "BLOCKED means training and real-world accuracy claims must not proceed. "
            "Do not fabricate annotations to satisfy gates."
        ),
    }
