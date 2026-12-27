"""Phase 4A vision tests — synthetic images + mocked detectors (no weight downloads)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.vision.classification import normalize_detection_class
from app.modules.vision.dataset import ensure_dataset_layout, validate_dataset
from app.modules.vision.detection import (
    DemoDetectionModel,
    DetectionService,
    ModelRegistry,
    YOLODetectionModel,
)
from app.modules.vision.evaluation import evaluate_detections, evaluate_ocr
from app.modules.vision.ocr import classify_ocr_status, normalize_marking_text
from app.modules.vision.preprocessing import preprocess_image, validate_image
from app.modules.vision.schemas import BoundingBox, DetectionBox, DetectionResult
from app.modules.vision.service import VisionAnalysisService


def _synthetic_pcb(path: Path) -> Path:
    img = Image.new("RGB", (320, 240), color=(20, 80, 40))
    draw = ImageDraw.Draw(img)
    draw.rectangle((40, 40, 120, 90), fill=(30, 30, 30))
    draw.rectangle((160, 100, 220, 140), fill=(200, 200, 200))
    img.save(path)
    return path


def test_image_validation_and_unsupported(tmp_path: Path) -> None:
    good = _synthetic_pcb(tmp_path / "board.png")
    meta = validate_image(good)
    assert meta["width"] == 320
    bad = tmp_path / "notes.txt"
    bad.write_text("not an image", encoding="utf-8")
    try:
        validate_image(bad)
        assert False, "expected ValueError"
    except ValueError as exc:
        assert "Unsupported" in str(exc) or "Invalid" in str(exc)


def test_preprocessing_preserves_original(tmp_path: Path) -> None:
    source = _synthetic_pcb(tmp_path / "source.png")
    original_bytes = source.read_bytes()
    dest = tmp_path / "processed.png"
    result = preprocess_image(source, dest)
    assert dest.exists()
    assert source.read_bytes() == original_bytes
    assert result.meta["original_preserved"] is True
    assert result.meta["processed_width"] >= 32


def test_bounding_box_and_detection_filter(monkeypatch, tmp_path: Path) -> None:
    settings = get_settings()
    settings.vision_confidence_threshold = 0.5
    settings.vision_yolo_weights = ""
    get_settings.cache_clear()

    class FakeModel(DemoDetectionModel):
        def predict(self, image_path: Path) -> DetectionResult:
            return DetectionResult(
                detections=[
                    DetectionBox("resistor", 0.9, BoundingBox(10, 10, 50, 40)),
                    DetectionBox("capacitor", 0.2, BoundingBox(60, 60, 90, 90)),  # review band
                    DetectionBox("inductor", 0.05, BoundingBox(5, 5, 20, 20)),  # below review floor
                    DetectionBox("diode", 0.8, BoundingBox(100, 100, 90, 120)),  # invalid box
                ],
                model_name="fake",
                model_version="test",
                mode="test_mock",
            )

    service = DetectionService(get_settings())
    service.registry._model = FakeModel()
    img = _synthetic_pcb(tmp_path / "x.png")
    result = service.run(img)
    # precision_v1: accepted (>=0.4) + review (>=0.15); invalid / below-floor dropped
    assert len(result.detections) == 2
    by_class = {d.detection_class: d for d in result.detections}
    assert by_class["resistor"].display_tier == "accepted"
    assert by_class["capacitor"].display_tier == "review"
    assert "inductor" not in by_class
    assert "diode" not in by_class
    assert result.provenance.get("accepted_count") == 1
    assert result.provenance.get("review_count") == 1


def test_yolo_requires_local_weights(tmp_path: Path) -> None:
    model = YOLODetectionModel(str(tmp_path / "missing.pt"))
    try:
        model.load()
        assert False, "expected FileNotFoundError"
    except FileNotFoundError as exc:
        assert "never downloaded" in str(exc).lower() or "not found" in str(exc).lower()


def test_ocr_normalization_and_status() -> None:
    assert normalize_marking_text(" stm32f103 ") == "STM32F103"
    assert normalize_marking_text("@@@") is None
    assert classify_ocr_status(None, None) == "NO_TEXT_FOUND"
    assert classify_ocr_status("ABC", 0.9) == "CONFIRMED_TEXT"
    assert classify_ocr_status("ABC", 0.4) == "LOW_CONFIDENCE_TEXT"
    assert classify_ocr_status("ABC", 0.1) == "UNREADABLE"


def test_class_normalization() -> None:
    assert normalize_detection_class("IC") == "integrated_circuit"
    assert normalize_detection_class("unknown-widget") == "other"


def test_dataset_validate(tmp_path: Path) -> None:
    root = tmp_path / "vision"
    ensure_dataset_layout(root)
    report = validate_dataset(root)
    assert report["dataset_version"]
    assert report["valid"] is True


def test_evaluation_helpers() -> None:
    det = evaluate_detections(
        [{"class": "resistor", "box": [0, 0, 10, 10], "confidence": 0.9}],
        [{"class": "resistor", "box": [1, 1, 9, 9]}],
    )
    assert det["precision"] == 1.0
    assert det["f1"] == 1.0
    assert det["mAP50"] is not None and det["mAP50"] >= 0.9
    assert det["mAP50_95"] is not None
    ocr = evaluate_ocr(["ABC"], ["ABC"])
    assert ocr["exact_marking_match_rate"] == 1.0
    empty = evaluate_detections([], [])
    assert empty["mAP50"] is None
    assert empty["note"]


def test_model_registry_uses_active_pt(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("VISION_YOLO_WEIGHTS", "")
    monkeypatch.setenv("VISION_DATASET_DIR", str(tmp_path))
    get_settings.cache_clear()
    weights_dir = tmp_path / "weights"
    weights_dir.mkdir()
    # Empty file is enough to exercise path resolution (do not load ultralytics here)
    active = weights_dir / "active.pt"
    active.write_bytes(b"not-a-real-checkpoint")
    settings = get_settings()
    registry = ModelRegistry(settings)
    assert registry._resolved_weights_path() == str(active.resolve())
    get_settings.cache_clear()


def test_vision_service_demo_mode(db_session: Session, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("VISION_YOLO_WEIGHTS", "")
    monkeypatch.setenv("VISION_ARTIFACT_DIR", str(tmp_path / "artifacts"))
    monkeypatch.setenv("VISION_DATASET_DIR", str(tmp_path / "dataset"))
    get_settings.cache_clear()
    img = _synthetic_pcb(tmp_path / "pcb.png")
    service = VisionAnalysisService(db_session)
    result = service.analyze_image_path(img, original_filename="pcb.png")
    assert result.mode == "demo"
    assert result.processing_status.value in {"demo", "completed"}
    assert len(result.detections) == 0
    assert result.processed_image_path
    assert Path(result.processed_image_path).exists()
    # original upload preserved separately
    assert result.source_file_id is not None
    get_settings.cache_clear()


def test_vision_api(client: TestClient, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("VISION_YOLO_WEIGHTS", "")
    monkeypatch.setenv("VISION_ARTIFACT_DIR", str(tmp_path / "artifacts"))
    monkeypatch.setenv("VISION_DATASET_DIR", str(tmp_path / "dataset"))
    get_settings.cache_clear()

    models = client.get("/api/v1/vision/models")
    assert models.status_code == 200
    assert models.json()["demo_mode"] is True

    stats = client.get("/api/v1/vision/datasets/statistics")
    assert stats.status_code == 200

    validated = client.post("/api/v1/vision/datasets/validate")
    assert validated.status_code == 200

    img_path = _synthetic_pcb(tmp_path / "api_pcb.png")
    with img_path.open("rb") as handle:
        response = client.post(
            "/api/v1/vision/analyze",
            files={"file": ("api_pcb.png", handle, "image/png")},
        )
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "demo"
    assert body["detection_count"] == 0
    assert "chemically" in body["disclaimer"].lower() or "chemical" in body["disclaimer"].lower()

    analysis_id = body["id"]
    detail = client.get(f"/api/v1/vision/analyses/{analysis_id}")
    assert detail.status_code == 200
    dets = client.get(f"/api/v1/vision/analyses/{analysis_id}/detections")
    assert dets.status_code == 200
    assert dets.json() == []
    ocr = client.get(f"/api/v1/vision/analyses/{analysis_id}/ocr")
    assert ocr.status_code == 200
    listed = client.get("/api/v1/vision/analyses")
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1
    get_settings.cache_clear()
