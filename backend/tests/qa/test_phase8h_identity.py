"""Phase 8H — identity verification: OCR never auto-IDENTIFIES; human-only path."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy.orm import Session

from app.modules.identification.service import ComponentIdentificationService
from app.modules.vision.integration import VisionIntegrationService
from app.modules.vision.matching import (
    STATUS_IDENTIFIED,
    STATUS_REQUIRES_REVIEW,
    STATUS_UNIDENTIFIED,
    VisionMatchingService,
    is_human_verified_identity,
)
from tests.test_vision_integration import _seed_pcb_with_detection


def test_ocr_exact_match_requires_review_not_identified(db_session: Session) -> None:
    id_svc = ComponentIdentificationService(db_session)
    comp = id_svc.register_component(
        part_number="LM7805CT", manufacturer_name="TI", is_synthetic_fixture=True
    )
    db_session.commit()
    _, det = _seed_pcb_with_detection(db_session, ocr_text="LM7805CT", ocr_conf=0.99)
    updated = VisionMatchingService(db_session).associate_detection(det.id)
    assert updated.identification_status == STATUS_REQUIRES_REVIEW
    assert updated.match_source == "ocr_exact_pending_review"
    assert updated.selected_component_id is None
    assert not is_human_verified_identity(updated)
    assert any(m.component_id == comp.id for m in updated.matches)


def test_human_confirm_sets_identified_with_audit(db_session: Session) -> None:
    id_svc = ComponentIdentificationService(db_session)
    comp = id_svc.register_component(
        part_number="STM32F103C8T6", manufacturer_name="ST", is_synthetic_fixture=True
    )
    db_session.commit()
    _, det = _seed_pcb_with_detection(db_session, ocr_text="STM32F103C8T6", ocr_conf=0.95)
    VisionMatchingService(db_session).associate_detection(det.id)
    confirmed = VisionIntegrationService(db_session).review_detection(
        det.id,
        action="confirm",
        component_id=comp.id,
        notes="Phase8H human verify",
        reviewer_id=str(uuid4()),
        reviewer_email="qa@example.com",
    )
    assert confirmed.identification_status == STATUS_IDENTIFIED
    assert confirmed.match_source == "human_reviewed"
    assert is_human_verified_identity(confirmed)
    assert any(r.action == "confirm" for r in confirmed.reviews)
    snap = confirmed.reviews[-1].snapshot or {}
    assert snap.get("reviewer_email") == "qa@example.com"
    assert snap.get("verification_decision") == "confirm"
    assert snap.get("reviewed_at")


def test_reject_clears_identity(db_session: Session) -> None:
    id_svc = ComponentIdentificationService(db_session)
    comp = id_svc.register_component(
        part_number="ABC123", manufacturer_name="X", is_synthetic_fixture=True
    )
    db_session.commit()
    _, det = _seed_pcb_with_detection(db_session, ocr_text="ABC123", ocr_conf=0.9)
    VisionMatchingService(db_session).associate_detection(det.id)
    integ = VisionIntegrationService(db_session)
    integ.review_detection(det.id, action="confirm", component_id=comp.id, reviewer_email="r@e.com")
    rejected = integ.review_detection(det.id, action="reject", notes="wrong", reviewer_email="r@e.com")
    assert rejected.identification_status == STATUS_UNIDENTIFIED
    assert not is_human_verified_identity(rejected)


def test_transfer_rejects_ocr_pending_without_human(db_session: Session) -> None:
    from pathlib import Path
    import tempfile
    from app.db.models import (
        Analysis,
        AnalysisStatus,
        ComponentDetection,
        FileKind,
        PCBImageAnalysis,
        UploadStatus,
        UploadedFile,
        VisionProcessingStatus,
        VisualBOM,
        VisualBOMLine,
    )
    from app.modules.ingestion.bootstrap import ensure_default_project
    from app.modules.ingestion.hashing import sha256_file

    id_svc = ComponentIdentificationService(db_session)
    comp = id_svc.register_component(part_number="ZZ99", manufacturer_name="Z", is_synthetic_fixture=True)
    db_session.commit()

    project = ensure_default_project(db_session)
    analysis = Analysis(
        id=uuid4(),
        project_id=project.id,
        title="8h",
        status=AnalysisStatus.completed,
        input_type="pcb_image",
    )
    db_session.add(analysis)
    db_session.flush()
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp.write(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)
        path = Path(tmp.name)
    upload = UploadedFile(
        id=uuid4(),
        analysis_id=analysis.id,
        original_filename="t.png",
        sanitized_filename=path.name,
        stored_path=str(path),
        content_type="image/png",
        detected_content_type="image/png",
        size_bytes=path.stat().st_size,
        sha256=sha256_file(path),
        file_kind=FileKind.pcb_image,
        status=UploadStatus.completed,
    )
    db_session.add(upload)
    pcb = PCBImageAnalysis(
        id=uuid4(),
        analysis_id=analysis.id,
        source_file_id=upload.id,
        processing_status=VisionProcessingStatus.completed,
        mode="custom_weights",
    )
    db_session.add(pcb)
    db_session.flush()
    det = ComponentDetection(
        id=uuid4(),
        pcb_analysis_id=pcb.id,
        detection_class="integrated_circuit",
        bounding_box={"x1": 0, "y1": 0, "x2": 1, "y2": 1},
        detection_confidence=0.9,
        identification_status=STATUS_REQUIRES_REVIEW,
        match_source="ocr_exact_pending_review",
        selected_component_id=None,
    )
    db_session.add(det)
    vb = VisualBOM(id=uuid4(), pcb_analysis_id=pcb.id, summary={})
    db_session.add(vb)
    db_session.flush()
    # Spoof: IDENTIFIED without human_reviewed must still be skipped
    db_session.add(
        VisualBOMLine(
            id=uuid4(),
            visual_bom_id=vb.id,
            detection_id=det.id,
            component_id=comp.id,
            detection_class="integrated_circuit",
            detection_confidence=0.9,
            identification_status=STATUS_IDENTIFIED,
            review_status="pending_human_review",
        )
    )
    db_session.commit()
    result = VisionIntegrationService(db_session).transfer_to_phase3(
        vb.id, only_confirmed=True, auto_analyze=False
    )
    assert result["bom_lines_created"] == 0
    assert result["skipped_lines"] >= 1
