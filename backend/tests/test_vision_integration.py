"""Phase 4B vision ↔ component integration tests (synthetic fixtures)."""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import (
    ComponentDetection,
    OCRRecognitionStatus,
    OCRResult,
    PCBImageAnalysis,
    VisionProcessingStatus,
)
from app.modules.crm_srm.import_materials import import_materials
from app.modules.identification.service import ComponentIdentificationService
from app.modules.vision.integration import VisionIntegrationService
from app.modules.vision.matching import (
    STATUS_AMBIGUOUS,
    STATUS_IDENTIFIED,
    STATUS_UNIDENTIFIED,
    VisionMatchingService,
)

DATASET = Path(__file__).resolve().parents[2] / "data" / "reference" / "materials_eu_2024_1252.json"


def _seed_pcb_with_detection(
    db: Session,
    *,
    ocr_text: str | None,
    ocr_conf: float | None = 0.9,
    detection_class: str = "integrated_circuit",
) -> tuple[PCBImageAnalysis, ComponentDetection]:
    # Minimal PCB analysis + detection without running YOLO
    from app.db.models import Analysis, AnalysisStatus, FileKind, UploadStatus, UploadedFile
    from app.modules.ingestion.bootstrap import ensure_default_project

    project = ensure_default_project(db)
    shell = Analysis(
        id=uuid.uuid4(),
        project_id=project.id,
        title="synthetic vision",
        status=AnalysisStatus.completed,
        input_type="pcb_image",
    )
    db.add(shell)
    db.flush()
    uploaded = UploadedFile(
        id=uuid.uuid4(),
        analysis_id=shell.id,
        original_filename="synthetic.png",
        sanitized_filename="synthetic.png",
        stored_path="synthetic.png",
        content_type="image/png",
        detected_content_type="image/png",
        size_bytes=10,
        sha256="0" * 64,
        file_kind=FileKind.pcb_image,
        status=UploadStatus.completed,
    )
    db.add(uploaded)
    db.flush()
    pcb = PCBImageAnalysis(
        id=uuid.uuid4(),
        analysis_id=shell.id,
        source_file_id=uploaded.id,
        processing_status=VisionProcessingStatus.completed,
        mode="test_fixture",
        message="SYNTHETIC fixture — not real YOLO output",
        model_version="synthetic",
    )
    db.add(pcb)
    db.flush()
    det = ComponentDetection(
        id=uuid.uuid4(),
        pcb_analysis_id=pcb.id,
        detection_class=detection_class,
        bounding_box={"x1": 10, "y1": 10, "x2": 80, "y2": 60},
        detection_confidence=0.91,
        crop_path=None,
        identification_status="DETECTED",
    )
    db.add(det)
    db.flush()
    if ocr_text is not None:
        db.add(
            OCRResult(
                id=uuid.uuid4(),
                detection_id=det.id,
                raw_text=ocr_text,
                normalized_text=ocr_text.upper().replace(" ", ""),
                ocr_confidence=ocr_conf,
                recognition_status=OCRRecognitionStatus.confirmed_text
                if (ocr_conf or 0) >= 0.75
                else OCRRecognitionStatus.low_confidence_text,
                engine="synthetic",
            )
        )
    db.commit()
    return pcb, det


def test_exact_and_alias_and_ambiguous(db_session: Session) -> None:
    id_svc = ComponentIdentificationService(db_session)
    a = id_svc.register_component(part_number="LM7805CT", manufacturer_name="Texas Instruments", is_synthetic_fixture=True)
    id_svc.register_component(part_number="LM7805CT-ND", manufacturer_name="DigiKey Listing", is_synthetic_fixture=True)
    db_session.commit()

    pcb, det = _seed_pcb_with_detection(db_session, ocr_text="LM7805CT", ocr_conf=0.95)
    matcher = VisionMatchingService(db_session)
    updated = matcher.associate_detection(det.id)
    # Phase 8H: OCR exact match must NOT auto-IDENTIFY
    assert updated.identification_status != STATUS_IDENTIFIED
    assert updated.identification_status in {"REQUIRES_REVIEW", "IDENTIFICATION_CANDIDATE", STATUS_AMBIGUOUS}
    assert updated.match_source != "automatic"
    assert any(m.matching_method == "exact_part_number" for m in updated.matches)
    assert any(m.component_id == a.id for m in updated.matches)

    # Ambiguous: OCR matches substring of two parts
    pcb2, det2 = _seed_pcb_with_detection(db_session, ocr_text="LM7805", ocr_conf=0.9)
    updated2 = matcher.associate_detection(det2.id)
    assert len(updated2.matches) >= 1
    # partial matches should not silently invent manufacturer
    for m in updated2.matches:
        assert m.evidence is not None
        assert "ocr_normalized" in m.evidence


def test_missing_ocr_and_empty_detections(db_session: Session) -> None:
    pcb, det = _seed_pcb_with_detection(db_session, ocr_text=None)
    matcher = VisionMatchingService(db_session)
    updated = matcher.associate_detection(det.id)
    assert updated.identification_status == "DETECTED"
    assert updated.matches == [] or len(updated.matches) == 0

    result = matcher.associate_analysis(pcb.id)
    assert result["processed"] == 1


def test_manual_confirm_reject_ocr_correction_history(db_session: Session) -> None:
    id_svc = ComponentIdentificationService(db_session)
    comp = id_svc.register_component(part_number="STM32F103C8T6", manufacturer_name="ST", is_synthetic_fixture=True)
    db_session.commit()
    _, det = _seed_pcb_with_detection(db_session, ocr_text="STM32", ocr_conf=0.5)
    matcher = VisionMatchingService(db_session)
    matcher.associate_detection(det.id)
    integ = VisionIntegrationService(db_session)

    confirmed = integ.review_detection(det.id, action="confirm", component_id=comp.id, notes="Human confirm")
    assert confirmed.identification_status == STATUS_IDENTIFIED
    assert confirmed.match_source == "human_reviewed"
    assert confirmed.selected_component_id == comp.id
    assert len(confirmed.reviews) >= 1

    rejected = integ.review_detection(det.id, action="reject", notes="Wrong")
    assert rejected.identification_status == STATUS_UNIDENTIFIED

    # OCR correction preserves original OCR row
    _, det2 = _seed_pcb_with_detection(db_session, ocr_text="WRONG", ocr_conf=0.9)
    corrected = integ.review_detection(det2.id, action="correct_ocr", corrected_ocr="STM32F103C8T6")
    assert corrected.corrected_ocr_text == "STM32F103C8T6"
    assert corrected.ocr_results[0].raw_text == "WRONG"
    assert any(r.action == "correct_ocr" for r in corrected.reviews)


def test_visual_bom_grouping_and_transfer(db_session: Session, tmp_path: Path, monkeypatch) -> None:
    import_materials(db_session, dataset_path=DATASET)
    id_svc = ComponentIdentificationService(db_session)
    # Seed via Phase 2 identify so materials exist
    from app.modules.identification.service import IdentifyRequest

    identified = id_svc.identify_component(
        IdentifyRequest(manufacturer="TI", part_number="LM7805CT", attach_synthetic_materials=True)
    )
    assert identified.component is not None
    component = identified.component

    pcb, det1 = _seed_pcb_with_detection(db_session, ocr_text="LM7805CT", ocr_conf=0.95)
    _, det2 = _seed_pcb_with_detection(db_session, ocr_text="LM7805CT", ocr_conf=0.95)
    # Attach second detection to same PCB
    det2.pcb_analysis_id = pcb.id
    db_session.commit()

    matcher = VisionMatchingService(db_session)
    matcher.associate_detection(det1.id)
    matcher.associate_detection(det2.id)
    integ = VisionIntegrationService(db_session)
    integ.review_detection(det1.id, action="confirm", component_id=component.id)
    integ.review_detection(det2.id, action="confirm", component_id=component.id)

    visual = integ.generate_visual_bom(pcb.id)
    assert visual.summary["total_detections"] >= 2
    assert any(line.quantity >= 2 for line in visual.lines if line.component_id == component.id)

    transfer = integ.transfer_to_phase3(visual.id, board_name="From vision", auto_analyze=True)
    assert transfer["bom_lines_created"] >= 1
    assert transfer["bom_analysis_id"]

    # Duplicate transfer blocked
    try:
        integ.transfer_to_phase3(visual.id)
        assert False, "expected duplicate transfer error"
    except ValueError as exc:
        assert "Already transferred" in str(exc)

    trace = integ.detection_traceability(det1.id)
    assert trace["confidence_dimensions"]["combined"] is None
    assert trace["visual_bom_lines"]


def test_vision_integration_api(client: TestClient, db_session: Session, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("VISION_YOLO_WEIGHTS", "")
    monkeypatch.setenv("VISION_ARTIFACT_DIR", str(tmp_path / "artifacts"))
    monkeypatch.setenv("VISION_DATASET_DIR", str(tmp_path / "dataset"))
    get_settings.cache_clear()

    id_svc = ComponentIdentificationService(db_session)
    comp = id_svc.register_component(part_number="LM7805CT", manufacturer_name="TI", is_synthetic_fixture=True)
    db_session.commit()
    pcb, det = _seed_pcb_with_detection(db_session, ocr_text="LM7805CT", ocr_conf=0.95)

    assoc = client.post(f"/api/v1/vision/detections/{det.id}/associate")
    assert assoc.status_code == 200
    cands = client.get(f"/api/v1/vision/detections/{det.id}/candidates")
    assert cands.status_code == 200
    assert isinstance(cands.json(), list)

    review = client.post(
        f"/api/v1/vision/detections/{det.id}/review",
        json={"action": "confirm", "component_id": str(comp.id), "notes": "ok"},
    )
    assert review.status_code == 200
    assert review.json()["identification_status"] == "IDENTIFIED"
    assert review.json()["match_source"] == "human_reviewed"

    history = client.get(f"/api/v1/vision/detections/{det.id}/reviews")
    assert history.status_code == 200
    assert len(history.json()) >= 1

    vb = client.post(f"/api/v1/vision/analyses/{pcb.id}/visual-bom")
    assert vb.status_code == 200
    visual_id = vb.json()["id"]

    got = client.get(f"/api/v1/vision/visual-boms/{visual_id}")
    assert got.status_code == 200

    transfer = client.post(
        f"/api/v1/vision/visual-boms/{visual_id}/transfer",
        json={"board_name": "API board", "only_confirmed": True, "auto_analyze": False},
    )
    assert transfer.status_code == 200
    assert transfer.json()["bom_analysis_id"]

    dup = client.post(
        f"/api/v1/vision/visual-boms/{visual_id}/transfer",
        json={"only_confirmed": True},
    )
    assert dup.status_code == 400

    trace = client.get(f"/api/v1/vision/detections/{det.id}/traceability")
    assert trace.status_code == 200
    get_settings.cache_clear()
