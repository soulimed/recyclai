"""End-to-end workflows A–E — synthetic fixtures; vision uses labelled mocks."""

from __future__ import annotations

import uuid
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.models import (
    ComponentDetection,
    EvidenceType,
    OCRRecognitionStatus,
    OCRResult,
    PCBImageAnalysis,
    VisionProcessingStatus,
)
from app.modules.composition.material_extraction import map_and_persist_materials
from app.modules.crm_srm.import_materials import import_materials
from app.modules.identification.service import ComponentIdentificationService
from app.modules.vision.integration import VisionIntegrationService

DATASET = Path(__file__).resolve().parents[3] / "data" / "reference" / "materials_eu_2024_1252.json"
FIXTURE_CSV = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic_bom.csv"


def test_workflow_a_document_to_bom(client: TestClient, db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    with FIXTURE_CSV.open("rb") as handle:
        response = client.post(
            "/api/v1/bom/import",
            files={"file": ("synthetic_bom.csv", handle, "text/csv")},
            data={"board_name": "E2E Board A", "auto_analyze": "true"},
        )
    assert response.status_code == 200
    body = response.json()
    assert body["total_rows"] >= 1
    assert body["validation_report"] is not None or body["valid_rows"] >= 0
    assert "summary_snapshot" in body or body.get("analysis_status")
    detail = client.get(f"/api/v1/bom/{body['id']}")
    assert detail.status_code == 200
    assert len(detail.json()["lines"]) >= 1


def test_workflow_a_invalid_bom_retained(client: TestClient, db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    bad = b"Part,Qty\n,abc\n"
    response = client.post(
        "/api/v1/bom/import",
        files={"file": ("bad.csv", BytesIO(bad), "text/csv")},
        data={"board_name": "Invalid BOM", "auto_analyze": "false"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["invalid_rows"] >= 1 or any(
        line.get("validation_status") == "invalid" for line in body.get("lines") or []
    )


def _seed_visual_identified(db: Session) -> tuple[str, str]:
    """Synthetic PCB + OCR matched to catalog component — labelled fixture, not YOLO."""
    import_materials(db, dataset_path=DATASET)
    id_service = ComponentIdentificationService(db)
    component = id_service.register_component(
        part_number="LM7805CT",
        manufacturer_name="TI",
        is_synthetic_fixture=True,
    )
    map_and_persist_materials(
        db,
        component,
        [{"name": "Copper", "mass_value": "1.0", "unit": "g"}],
        declaration_type="SYNTHETIC_FIXTURE_DECLARATION",
        evidence_type=EvidenceType.verified_dataset,
        document_reference="synthetic://e2e",
    )

    from app.db.models import Analysis, AnalysisStatus, FileKind, UploadStatus, UploadedFile
    from app.modules.ingestion.bootstrap import ensure_default_project

    project = ensure_default_project(db)
    shell = Analysis(
        id=uuid.uuid4(),
        project_id=project.id,
        title="E2E vision",
        status=AnalysisStatus.completed,
        input_type="pcb_image",
    )
    db.add(shell)
    db.flush()
    uploaded = UploadedFile(
        id=uuid.uuid4(),
        analysis_id=shell.id,
        original_filename="fixture.png",
        sanitized_filename="fixture.png",
        stored_path="fixture.png",
        content_type="image/png",
        detected_content_type="image/png",
        size_bytes=10,
        sha256="a" * 64,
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
        detection_class="integrated_circuit",
        bounding_box={"x1": 1, "y1": 1, "x2": 20, "y2": 20},
        detection_confidence=0.95,
        identification_status="DETECTED",
    )
    db.add(det)
    db.flush()
    db.add(
        OCRResult(
            id=uuid.uuid4(),
            detection_id=det.id,
            raw_text="LM7805CT",
            normalized_text="LM7805CT",
            ocr_confidence=0.95,
            recognition_status=OCRRecognitionStatus.confirmed_text,
            engine="synthetic",
        )
    )
    db.commit()

    from app.modules.vision.matching import VisionMatchingService

    VisionMatchingService(db).associate_detection(det.id)
    integ = VisionIntegrationService(db)
    integ.review_detection(det.id, action="confirm", component_id=component.id, notes="E2E synthetic confirm")
    visual = integ.generate_visual_bom(pcb.id)
    assert visual is not None
    assert visual.lines
    return str(visual.id), str(component.id)


def test_workflow_b_pcb_to_visual_bom(db_session: Session) -> None:
    visual_id, _ = _seed_visual_identified(db_session)
    visual = VisionIntegrationService(db_session).get_visual_bom(uuid.UUID(visual_id))
    assert visual is not None
    assert visual.lines
    assert visual.pcb_analysis.message and "SYNTHETIC" in visual.pcb_analysis.message


def test_workflow_c_visual_to_estimation(client: TestClient, db_session: Session) -> None:
    visual_id, component_id = _seed_visual_identified(db_session)
    transfer = client.post(
        f"/api/v1/vision/visual-boms/{visual_id}/transfer",
        json={"board_name": "E2E Transfer", "only_confirmed": True, "auto_analyze": True},
    )
    assert transfer.status_code == 200
    bom_id = transfer.json()["bom_analysis_id"]
    assert bom_id

    # Duplicate transfer blocked
    again = client.post(
        f"/api/v1/vision/visual-boms/{visual_id}/transfer",
        json={"board_name": "E2E Transfer", "only_confirmed": True, "auto_analyze": True},
    )
    assert again.status_code == 400

    mass = client.post(
        f"/api/v1/estimation/components/{component_id}/mass",
        json={
            "original_value": "2",
            "original_unit": "g",
            "source_type": "VERIFIED_COMPONENT_WEIGHT",
            "verification_status": "VERIFIED",
        },
    )
    assert mass.status_code == 200

    run = client.post("/api/v1/estimation/runs", json={"bom_analysis_id": bom_id})
    assert run.status_code == 200
    assert "coverage" in run.json()
    assert run.json()["coverage"]["total_component_quantity"] >= 1


def test_workflow_d_estimation_to_report(client: TestClient, db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    with FIXTURE_CSV.open("rb") as handle:
        bom = client.post(
            "/api/v1/bom/import",
            files={"file": ("synthetic_bom.csv", handle, "text/csv")},
            data={"board_name": "Report Board", "auto_analyze": "true"},
        )
    assert bom.status_code == 200
    bom_id = bom.json()["id"]

    preview = client.post(
        "/api/v1/reports/preview",
        json={"report_type": "bom_analysis", "bom_analysis_id": bom_id},
    )
    assert preview.status_code == 200
    assert preview.json()["schema_version"] == "recyclai-report-v1"

    xlsx = client.post(
        "/api/v1/reports/generate",
        json={"report_type": "bom_analysis", "format": "xlsx", "bom_analysis_id": bom_id},
    )
    assert xlsx.status_code == 200
    pdf = client.post(
        "/api/v1/reports/generate",
        json={"report_type": "bom_analysis", "format": "pdf", "bom_analysis_id": bom_id},
    )
    assert pdf.status_code == 200

    hist = client.get("/api/v1/reports")
    assert hist.status_code == 200
    assert hist.json()["total"] >= 2

    dl = client.get(f"/api/v1/reports/{xlsx.json()['id']}/download")
    assert dl.status_code == 200
    assert dl.content[:2] == b"PK"


def test_workflow_e_assistant(client: TestClient, db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    with FIXTURE_CSV.open("rb") as handle:
        bom = client.post(
            "/api/v1/bom/import",
            files={"file": ("synthetic_bom.csv", handle, "text/csv")},
            data={"board_name": "Assist Board", "auto_analyze": "true"},
        )
    bom_id = bom.json()["id"]
    conv = client.post(
        "/api/v1/assistant/conversations",
        json={"title": "E2E", "bom_analysis_id": bom_id},
    )
    assert conv.status_code == 201
    cid = conv.json()["id"]
    msg = client.post(
        f"/api/v1/assistant/conversations/{cid}/messages",
        json={"content": "Summarize this BOM analysis"},
    )
    assert msg.status_code == 200
    assert msg.json()["intent"] == "BOM_ANALYSIS"
    assert msg.json()["evidence"]

    clarify = client.post(
        "/api/v1/assistant/conversations",
        json={"title": "No ctx"},
    )
    cid2 = clarify.json()["id"]
    bare = client.post(
        f"/api/v1/assistant/conversations/{cid2}/messages",
        json={"content": "What is the material inventory for this board?"},
    )
    assert bare.status_code == 200
    assert bare.json()["clarification_needed"] is True
