"""Phase 8D — registry / promotion invariants (no weight downloads)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.core.config import get_settings
from app.modules.vision.detection import ModelRegistry

REPO_ROOT = Path(__file__).resolve().parents[3]
VISION = REPO_ROOT / "data" / "vision"
REGISTRY = VISION / "MODEL_REGISTRY.json"
BASELINE = VISION / "weights" / "pcb_baseline_8c_best.pt"
IMPROVED = VISION / "weights" / "pcb_improved_8d_best.pt"
ACTIVE = VISION / "weights" / "active.pt"
COMPARISON = REPO_ROOT / "qa-reports" / "phase8d" / "comparison-latest.json"


@pytest.mark.skipif(not REGISTRY.is_file(), reason="Phase 8D registry not present")
def test_model_registry_json_records_8d_promotion() -> None:
    reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
    assert reg.get("active_source") == "pcb_improved_8d_best.pt"
    assert "pcb_baseline_8c_best.pt" in str(reg.get("phase8c_baseline_best") or "")
    held = reg.get("held_out_test") or {}
    base = (held.get("baseline_8c") or {}).get("map50")
    cand = (held.get("improved_8d") or {}).get("map50")
    assert isinstance(base, (int, float)) and isinstance(cand, (int, float))
    assert cand > base


@pytest.mark.skipif(not COMPARISON.is_file(), reason="Phase 8D comparison report missing")
def test_comparison_promoted_only_when_map50_better() -> None:
    cmp_ = json.loads(COMPARISON.read_text(encoding="utf-8"))
    assert cmp_["candidate_map50"] > cmp_["baseline_map50"]
    assert cmp_["promoted"] is True


@pytest.mark.skipif(
    not (BASELINE.is_file() and IMPROVED.is_file() and ACTIVE.is_file()),
    reason="Phase 8D checkpoints not on disk",
)
def test_baseline_retained_and_active_matches_improved() -> None:
    assert BASELINE.stat().st_size > 0
    assert IMPROVED.stat().st_size > 0
    # active should be a copy of the improved candidate (same size after promote)
    assert ACTIVE.stat().st_size == IMPROVED.stat().st_size
    # baseline must remain a distinct file (not overwritten)
    assert BASELINE.resolve() != ACTIVE.resolve()


def test_registry_finds_repo_active_with_default_dataset_dir(monkeypatch) -> None:
    """Default ./data/vision resolves to repo active.pt even when cwd is backend/."""
    if not ACTIVE.is_file():
        pytest.skip("active.pt not present")
    monkeypatch.setenv("VISION_YOLO_WEIGHTS", "")
    monkeypatch.setenv("VISION_DATASET_DIR", "./data/vision")
    get_settings.cache_clear()
    path = ModelRegistry(get_settings())._resolved_weights_path()
    get_settings.cache_clear()
    assert path
    assert Path(path).resolve() == ACTIVE.resolve()


def test_explicit_dataset_dir_without_weights_stays_demo(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("VISION_YOLO_WEIGHTS", "")
    monkeypatch.setenv("VISION_DATASET_DIR", str(tmp_path / "empty-vision"))
    get_settings.cache_clear()
    path = ModelRegistry(get_settings())._resolved_weights_path()
    get_settings.cache_clear()
    assert path == ""
