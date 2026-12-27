"""Phase 7C vision evaluation metrics — labelled synthetic fixtures only."""

from __future__ import annotations

from pathlib import Path

from app.modules.vision.dataset import (
    ensure_dataset_layout,
    near_duplicate_groups,
    validate_board_splits,
    validate_dataset,
)
from app.modules.vision.evaluation import (
    confidence_calibration,
    evaluate_component_matching,
    evaluate_detections,
    evaluate_ocr,
)


def test_empty_gt_does_not_claim_accuracy() -> None:
    report = evaluate_detections([], [])
    assert report["precision"] is None
    assert report["mAP50"] is None
    assert "not claimed" in report["note"].lower() or "No labelled" in report["note"]


def test_detection_metrics_on_synthetic_labels() -> None:
    gt = [
        {"class": "resistor", "box": [0.0, 0.0, 10.0, 10.0]},
        {"class": "capacitor", "box": [20.0, 20.0, 30.0, 30.0]},
    ]
    pred = [
        {"class": "resistor", "box": [0.0, 0.0, 10.0, 10.0], "confidence": 0.9},
        {"class": "capacitor", "box": [20.0, 20.0, 30.0, 30.0], "confidence": 0.8},
    ]
    report = evaluate_detections(pred, gt)
    assert report["precision"] == 1.0
    assert report["recall"] == 1.0
    assert report["f1"] == 1.0
    assert report["mAP50"] is not None and report["mAP50"] >= 0.9
    assert report["mAP50_95"] is not None


def test_false_positive_lowers_precision() -> None:
    gt = [{"class": "resistor", "box": [0.0, 0.0, 10.0, 10.0]}]
    pred = [
        {"class": "resistor", "box": [0.0, 0.0, 10.0, 10.0], "confidence": 0.9},
        {"class": "diode", "box": [50.0, 50.0, 60.0, 60.0], "confidence": 0.7},
    ]
    report = evaluate_detections(pred, gt)
    assert report["fp"] == 1
    assert report["precision"] == 0.5


def test_image_id_prevents_cross_image_match() -> None:
    """Phase 8J: same normalized box on different images must not count as TP."""
    gt = [
        {"class": "resistor", "box": [0.1, 0.1, 0.2, 0.2], "image_id": "a.jpg"},
        {"class": "resistor", "box": [0.1, 0.1, 0.2, 0.2], "image_id": "b.jpg"},
    ]
    # Prediction only for image a — must not match b's GT
    pred = [
        {"class": "resistor", "box": [0.1, 0.1, 0.2, 0.2], "confidence": 0.9, "image_id": "a.jpg"},
    ]
    report = evaluate_detections(pred, gt)
    assert report["image_id_enforced"] is True
    assert report["tp"] == 1
    assert report["fn"] == 1
    assert report["fp"] == 0
    assert report["recall"] == 0.5


def test_image_id_optional_for_legacy_fixtures() -> None:
    gt = [{"class": "resistor", "box": [0.0, 0.0, 10.0, 10.0]}]
    pred = [{"class": "resistor", "box": [0.0, 0.0, 10.0, 10.0], "confidence": 0.9}]
    report = evaluate_detections(pred, gt)
    assert report["image_id_enforced"] is False
    assert report["tp"] == 1


def test_ocr_and_matching_synthetic() -> None:
    ocr = evaluate_ocr(["LM7805", "ABC"], ["LM7805", "ABC"])
    assert ocr["exact_marking_match_rate"] == 1.0
    match = evaluate_component_matching(
        [],
        [
            {"expected_part": "A", "predicted_part": "A", "synthetic": True},
            {"expected_part": "B", "predicted_part": "C", "synthetic": True},
        ],
    )
    assert match["top1_accuracy"] == 0.5
    assert "synthetic" in match["fixture_kind"]


def test_calibration_bins() -> None:
    gt = [{"class": "resistor", "box": [0.0, 0.0, 10.0, 10.0]}]
    pred = [
        {"class": "resistor", "box": [0.0, 0.0, 10.0, 10.0], "confidence": 0.95},
        {"class": "resistor", "box": [40.0, 40.0, 50.0, 50.0], "confidence": 0.2},
    ]
    cal = confidence_calibration(pred, gt)
    assert cal["false_positives"] >= 1
    assert isinstance(cal["bins"], list)


def test_dataset_layout_and_board_split(tmp_path: Path) -> None:
    root = tmp_path / "vision"
    ensure_dataset_layout(root)
    report = validate_dataset(root)
    assert report["paired_samples"] == 0
    board = validate_board_splits(root, board_groups={})
    assert board["checked"] is False
    # Create same board in train+test → leakage
    (root / "train" / "images").mkdir(parents=True, exist_ok=True)
    (root / "test" / "images").mkdir(parents=True, exist_ok=True)
    (root / "train" / "images" / "a.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 20)
    (root / "test" / "images" / "b.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 20)
    leak = validate_board_splits(root, board_groups={"a": "board1", "b": "board1"})
    assert leak["valid"] is False
    assert leak["leakage"]


def test_near_duplicates(tmp_path: Path) -> None:
    root = tmp_path / "vision"
    ensure_dataset_layout(root)
    payload = b"\x89PNG\r\n\x1a\n" + b"NEAR" * 50
    (root / "train" / "images" / "x.png").write_bytes(payload)
    (root / "val" / "images" / "y.png").write_bytes(payload)
    groups = near_duplicate_groups(root)
    assert groups
