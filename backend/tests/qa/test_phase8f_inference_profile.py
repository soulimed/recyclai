"""Phase 8F — inference profile filters (no weight downloads / no training)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.core.config import get_settings
from app.modules.vision.detection import ModelRegistry
from app.modules.vision.inference_profile import (
    InferenceProfile,
    apply_profile,
    apply_profile_per_image,
    baseline_profile,
    load_profile,
)

REPO = Path(__file__).resolve().parents[3]
VISION = REPO / "data" / "vision"
PRECISION = VISION / "inference_profiles" / "precision_v1.json"


def test_apply_profile_splits_accepted_and_review() -> None:
    preds = [
        {"class": "resistor", "box": [0.1, 0.1, 0.2, 0.2], "confidence": 0.9},
        {"class": "resistor", "box": [0.3, 0.3, 0.4, 0.4], "confidence": 0.2},
        {"class": "capacitor", "box": [0.5, 0.5, 0.6, 0.6], "confidence": 0.05},
    ]
    profile = InferenceProfile(
        name="t",
        global_confidence=0.4,
        review_conf_floor=0.15,
        preserve_uncertain_for_review=True,
        nms_iou=0.45,
        duplicate_iou=0.85,
    )
    split = apply_profile(preds, profile)
    assert len(split["accepted"]) == 1
    assert split["accepted"][0]["confidence"] == 0.9
    assert len(split["review"]) == 1
    assert split["review"][0]["confidence"] == 0.2


def test_class_specific_threshold() -> None:
    preds = [
        {"class": "other", "box": [0.1, 0.1, 0.2, 0.2], "confidence": 0.45},
        {"class": "resistor", "box": [0.3, 0.3, 0.4, 0.4], "confidence": 0.45},
    ]
    profile = InferenceProfile(
        name="t",
        global_confidence=0.4,
        class_confidence={"other": 0.55},
        preserve_uncertain_for_review=False,
    )
    split = apply_profile(preds, profile)
    assert [p["class"] for p in split["accepted"]] == ["resistor"]


def test_duplicate_suppression() -> None:
    preds = [
        {"class": "ic", "box": [0.10, 0.10, 0.50, 0.50], "confidence": 0.9},
        {"class": "ic", "box": [0.11, 0.11, 0.49, 0.49], "confidence": 0.8},
    ]
    # normalize class names as used by apply (raw)
    for p in preds:
        p["class"] = "integrated_circuit"
    profile = InferenceProfile(name="t", global_confidence=0.25, nms_iou=0.45, duplicate_iou=0.8)
    split = apply_profile(preds, profile)
    assert len(split["accepted"]) == 1


def test_apply_profile_per_image_avoids_cross_image_nms() -> None:
    """Same normalized boxes on different images must both survive (Phase 8J)."""
    preds = [
        {
            "class": "resistor",
            "box": [0.10, 0.10, 0.50, 0.50],
            "confidence": 0.9,
            "image_id": "a.jpg",
        },
        {
            "class": "resistor",
            "box": [0.10, 0.10, 0.50, 0.50],
            "confidence": 0.85,
            "image_id": "b.jpg",
        },
    ]
    profile = InferenceProfile(name="t", global_confidence=0.25, nms_iou=0.45, duplicate_iou=0.8)
    global_split = apply_profile(preds, profile)
    per_img = apply_profile_per_image(preds, profile)
    assert len(global_split["accepted"]) == 1
    assert len(per_img["accepted"]) == 2


@pytest.mark.skipif(not PRECISION.is_file(), reason="precision_v1 profile not generated")
def test_precision_profile_file_is_validation_selected() -> None:
    data = json.loads(PRECISION.read_text(encoding="utf-8"))
    assert data["name"] == "precision_v1"
    assert data["selected_on"] == "validation"
    assert data["global_confidence"] >= 0.25
    assert data.get("provenance", {}).get("no_training") is True


def test_load_baseline_profile(tmp_path: Path) -> None:
    p = baseline_profile()
    assert p.global_confidence == 0.25
    loaded = load_profile(VISION if VISION.exists() else tmp_path, "baseline_v1")
    assert loaded.global_confidence == 0.25


def test_registry_exposes_inference_profile(monkeypatch) -> None:
    monkeypatch.setenv("VISION_YOLO_WEIGHTS", "")
    monkeypatch.setenv("VISION_DATASET_DIR", str(VISION if VISION.exists() else Path("missing")))
    monkeypatch.setenv("VISION_INFERENCE_PROFILE", "baseline_v1")
    get_settings.cache_clear()
    desc = ModelRegistry(get_settings()).describe()
    get_settings.cache_clear()
    assert "inference_profile" in desc
    assert desc["inference_profile"]["name"] in {"baseline_v1", "precision_v1"}
