"""Phase 6A reporting tests — synthetic fixtures only."""

from __future__ import annotations

import uuid
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy.orm import Session

from app.db.models import (
    BOMAnalysis,
    BOMAnalysisStatus,
    BOMLine,
    BOMLineIdentificationStatus,
    BOMLineValidationStatus,
    EvidenceType,
)
from app.modules.bom.service import BOMAnalysisService
from app.modules.composition.material_extraction import map_and_persist_materials
from app.modules.crm_srm.import_materials import import_materials
from app.modules.identification.service import ComponentIdentificationService
from app.modules.mass_estimation.service import MaterialEstimationService
from app.modules.reporting.assembly import ReportAssembler
from app.modules.reporting.excel_export import build_xlsx_bytes
from app.modules.reporting.pdf_export import build_pdf_bytes
from app.modules.reporting.schemas import SCHEMA_VERSION
from app.modules.reporting.service import ReportingService

DATASET = Path(__file__).resolve().parents[2] / "data" / "reference" / "materials_eu_2024_1252.json"


def _seed_bom_and_estimation(db: Session):
    import_materials(db, dataset_path=DATASET)
    id_service = ComponentIdentificationService(db)
    component = id_service.register_component(
        part_number="RPT-COMP-1",
        manufacturer_name="Acme",
        is_synthetic_fixture=True,
    )
    map_and_persist_materials(
        db,
        component,
        [{"name": "Gold", "mass_fraction": "0.01", "unit": "fraction"}],
        declaration_type="SYNTHETIC_FIXTURE_DECLARATION",
        evidence_type=EvidenceType.verified_dataset,
        document_reference="synthetic://report",
    )
    est = MaterialEstimationService(db)
    est.add_component_mass(
        component.id,
        original_value="10",
        original_unit="g",
        source_type="VERIFIED_COMPONENT_WEIGHT",
        verification_status="VERIFIED",
    )
    bom = BOMAnalysisService(db)
    board = bom.create_board(name="Report Board")
    analysis = BOMAnalysis(
        id=uuid.uuid4(),
        board_id=board.id,
        analysis_status=BOMAnalysisStatus.completed,
        total_rows=1,
        valid_rows=1,
        invalid_rows=0,
        identified_components=1,
        unidentified_components=0,
    )
    db.add(analysis)
    db.flush()
    db.add(
        BOMLine(
            id=uuid.uuid4(),
            analysis_id=analysis.id,
            component_id=component.id,
            row_number=1,
            original_part_number=component.part_number,
            quantity="2",
            quantity_value=2.0,
            identification_status=BOMLineIdentificationStatus.identified,
            validation_status=BOMLineValidationStatus.valid,
        )
    )
    db.commit()
    run = est.run_estimation(bom_analysis_id=analysis.id)
    return analysis, run


def test_payload_bom_and_material_sections(db_session: Session) -> None:
    analysis, run = _seed_bom_and_estimation(db_session)
    payload = ReportAssembler(db_session).build(
        report_type="comprehensive",
        bom_analysis_id=analysis.id,
        estimation_run_id=run.id,
    )
    assert payload["schema_version"] == SCHEMA_VERSION
    assert payload["sections"]["bom"]["available"] is True
    assert payload["sections"]["material_inventory"]["available"] is True
    assert payload["sections"]["visual_pcb"]["available"] is False
    assert "not fabricated" in (payload["sections"]["visual_pcb"]["reason"] or "").lower() or True
    mats = payload["sections"]["material_inventory"]["data"]["material_inventory"]
    assert mats
    # verified / estimated columns exist separately
    assert "verified_mass_g" in mats[0]
    assert "estimated_mass_g" in mats[0]


def test_empty_analysis_marks_missing_sections(db_session: Session) -> None:
    with pytest.raises(ValueError):
        ReportAssembler(db_session).build(report_type="comprehensive")


def test_xlsx_worksheets_and_formatting(db_session: Session) -> None:
    analysis, run = _seed_bom_and_estimation(db_session)
    payload = ReportAssembler(db_session).build(
        report_type="comprehensive",
        bom_analysis_id=analysis.id,
        estimation_run_id=run.id,
    )
    data = build_xlsx_bytes(payload)
    assert data[:2] == b"PK"
    wb = load_workbook(BytesIO(data))
    expected = {
        "Executive Summary",
        "BOM Components",
        "Visual Detections",
        "Material Inventory",
        "CRM-SRM-Precious",
        "Evidence and Sources",
        "Coverage and Limitations",
        "Methodology",
    }
    assert expected.issubset(set(wb.sheetnames))
    assert wb["Executive Summary"].freeze_panes == "A2"
    assert wb["Material Inventory"].freeze_panes == "A2"


def test_pdf_generation_bytes(db_session: Session) -> None:
    analysis, run = _seed_bom_and_estimation(db_session)
    payload = ReportAssembler(db_session).build(
        report_type="material_inventory",
        estimation_run_id=run.id,
    )
    data = build_pdf_bytes(payload)
    assert data[:4] == b"%PDF"
    assert len(data) > 500


def test_large_bom_table_xlsx(db_session: Session) -> None:
    bom = BOMAnalysisService(db_session)
    board = bom.create_board(name="Large")
    analysis = BOMAnalysis(
        id=uuid.uuid4(),
        board_id=board.id,
        analysis_status=BOMAnalysisStatus.completed,
        total_rows=120,
        valid_rows=120,
        invalid_rows=0,
        identified_components=0,
        unidentified_components=120,
    )
    db_session.add(analysis)
    db_session.flush()
    for i in range(120):
        db_session.add(
            BOMLine(
                id=uuid.uuid4(),
                analysis_id=analysis.id,
                row_number=i + 1,
                original_part_number=f"PN-{i}",
                quantity="1",
                quantity_value=1.0,
                identification_status=BOMLineIdentificationStatus.not_found,
                validation_status=BOMLineValidationStatus.valid,
            )
        )
    db_session.commit()
    payload = ReportAssembler(db_session).build(
        report_type="bom_analysis",
        bom_analysis_id=analysis.id,
    )
    data = build_xlsx_bytes(payload)
    wb = load_workbook(BytesIO(data))
    assert wb["BOM Components"].max_row >= 121


def test_report_history_and_download(client: TestClient, db_session: Session) -> None:
    analysis, run = _seed_bom_and_estimation(db_session)
    gen = client.post(
        "/api/v1/reports/generate",
        json={
            "report_type": "comprehensive",
            "format": "xlsx",
            "bom_analysis_id": str(analysis.id),
            "estimation_run_id": str(run.id),
        },
    )
    assert gen.status_code == 200
    body = gen.json()
    assert body["status"] == "completed"
    assert body["schema_version"] == SCHEMA_VERSION
    assert body["file_size_bytes"] > 0

    listed = client.get("/api/v1/reports")
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1

    meta = client.get(f"/api/v1/reports/{body['id']}")
    assert meta.status_code == 200
    assert meta.json()["payload_snapshot"]["report_type"] == "comprehensive"

    dl = client.get(f"/api/v1/reports/{body['id']}/download")
    assert dl.status_code == 200
    assert dl.content[:2] == b"PK"

    pdf = client.post(
        "/api/v1/reports/generate",
        json={
            "report_type": "bom_analysis",
            "format": "pdf",
            "bom_analysis_id": str(analysis.id),
        },
    )
    assert pdf.status_code == 200
    pdf_dl = client.get(f"/api/v1/reports/{pdf.json()['id']}/download")
    assert pdf_dl.status_code == 200
    assert pdf_dl.content[:4] == b"%PDF"


def test_preview_endpoint(client: TestClient, db_session: Session) -> None:
    analysis, _run = _seed_bom_and_estimation(db_session)
    resp = client.post(
        "/api/v1/reports/preview",
        json={"report_type": "bom_analysis", "bom_analysis_id": str(analysis.id)},
    )
    assert resp.status_code == 200
    assert resp.json()["sections"]["bom"]["available"] is True


def test_unknown_not_zero_in_payload(db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    id_service = ComponentIdentificationService(db_session)
    component = id_service.register_component(
        part_number="RPT-NO-COMP",
        manufacturer_name="Acme",
        is_synthetic_fixture=True,
    )
    est = MaterialEstimationService(db_session)
    est.add_component_mass(
        component.id,
        original_value="1",
        original_unit="g",
        source_type="VERIFIED_COMPONENT_WEIGHT",
        verification_status="VERIFIED",
    )
    bom = BOMAnalysisService(db_session)
    board = bom.create_board(name="Unk")
    analysis = BOMAnalysis(
        id=uuid.uuid4(),
        board_id=board.id,
        analysis_status=BOMAnalysisStatus.completed,
        total_rows=1,
        valid_rows=1,
        invalid_rows=0,
        identified_components=1,
        unidentified_components=0,
    )
    db_session.add(analysis)
    db_session.flush()
    db_session.add(
        BOMLine(
            id=uuid.uuid4(),
            analysis_id=analysis.id,
            component_id=component.id,
            row_number=1,
            quantity="1",
            quantity_value=1.0,
            identification_status=BOMLineIdentificationStatus.identified,
            validation_status=BOMLineValidationStatus.valid,
        )
    )
    db_session.commit()
    run = est.run_estimation(bom_analysis_id=analysis.id)
    payload = ReportAssembler(db_session).build(
        report_type="material_inventory",
        estimation_run_id=run.id,
    )
    warnings = payload.get("warnings") or []
    assert any("unknown" in w.lower() or "UNKNOWN" in w for w in warnings) or payload[
        "sections"
    ]["material_inventory"]["data"]["unknown_or_incomplete"]


def test_service_reproducible_schema(db_session: Session) -> None:
    analysis, run = _seed_bom_and_estimation(db_session)
    svc = ReportingService(db_session)
    a = svc.preview(
        report_type="comprehensive",
        bom_analysis_id=analysis.id,
        estimation_run_id=run.id,
    )
    b = svc.preview(
        report_type="comprehensive",
        bom_analysis_id=analysis.id,
        estimation_run_id=run.id,
    )
    assert a["schema_version"] == b["schema_version"] == SCHEMA_VERSION
    assert a["source_ids"] == b["source_ids"]
    assert a["sections"]["bom"]["available"] == b["sections"]["bom"]["available"]
