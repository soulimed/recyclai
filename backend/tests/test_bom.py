"""Phase 3 BOM analysis tests — synthetic fixtures only."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy.orm import Session

from app.db.models import (
    BOMLineIdentificationStatus,
    ClaimVerificationLevel,
    EvidenceType,
    EstimationStatus,
)
from app.modules.bom.aggregation import aggregate_materials
from app.modules.bom.columns import detect_columns
from app.modules.bom.import_engine import import_bom
from app.modules.bom.service import BOMAnalysisService
from app.modules.composition.material_extraction import map_and_persist_materials
from app.modules.crm_srm.import_materials import import_materials
from app.modules.identification.service import ComponentIdentificationService

DATASET = Path(__file__).resolve().parents[2] / "data" / "reference" / "materials_eu_2024_1252.json"
FIXTURE_CSV = Path(__file__).resolve().parent / "fixtures" / "synthetic_bom.csv"


def _write_xlsx(path: Path) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.append(["Vendor", "MPN", "Qty", "Item Description", "RefDes"])
    ws.append(["TI", "LM7805CT", 4, "Regulator", "U10"])
    ws.append(["ST", "STM32F103C8T6", 2, "MCU", "U11"])
    ws.append(["Nobody", "ZZZ-NONE", 1, "Missing", "R9"])
    wb.save(path)
    return path


def test_column_detection_and_manual_mapping() -> None:
    headers = ["MPN", "Vendor", "Qty", "Item Description", "RefDes"]
    detected = detect_columns(headers)
    assert detected.mapping["part_number"] == "MPN"
    assert detected.mapping["manufacturer"] == "Vendor"
    assert detected.mapping["quantity"] == "Qty"
    assert detected.confidence in {"high", "medium"}

    ambiguous = detect_columns(["Part Number", "PN", "Manufacturer", "Quantity"])
    assert "part_number" in ambiguous.ambiguous or ambiguous.mapping["part_number"] is None


def test_csv_import_validation(tmp_path: Path) -> None:
    result = import_bom(FIXTURE_CSV)
    assert result.validation_report["total_rows"] >= 7
    assert result.validation_report["invalid_rows"] >= 3
    assert result.validation_report["duplicate_rows"] >= 1
    assert any(i["issue"] for i in result.validation_report["issues"])
    # Invalid rows are retained
    invalid = [r for r in result.rows if r.validation_status == "invalid"]
    assert len(invalid) >= 3
    assert all(r.error_message for r in invalid)


def test_excel_import(tmp_path: Path) -> None:
    path = _write_xlsx(tmp_path / "synthetic_bom.xlsx")
    result = import_bom(path)
    assert result.mapping["part_number"] == "MPN"
    assert result.validation_report["valid_rows"] >= 2


def test_manual_column_mapping(tmp_path: Path) -> None:
    path = tmp_path / "custom.csv"
    path.write_text(
        "Foo,Bar,Baz\nTI,LM7805CT,5\n",
        encoding="utf-8",
    )
    result = import_bom(
        path,
        manual_mapping={
            "manufacturer": "Foo",
            "part_number": "Bar",
            "quantity": "Baz",
            "description": None,
            "reference_designators": None,
        },
    )
    assert result.rows[0].original_part_number == "LM7805CT"
    assert result.rows[0].quantity_value == 5.0


def test_bom_analyze_partial_and_aggregation(db_session: Session, tmp_path: Path) -> None:
    import_materials(db_session, dataset_path=DATASET)
    service = BOMAnalysisService(db_session)
    analysis = service.import_bom_file(
        path=FIXTURE_CSV,
        original_filename="synthetic_bom.csv",
        board_name="Synthetic Board",
        auto_analyze=True,
    )
    assert analysis.analysis_status.value in {"partial", "needs_review", "completed"}
    assert analysis.valid_rows >= 1
    assert analysis.invalid_rows >= 1
    # Known synthetic catalog parts should identify
    identified = [
        l
        for l in analysis.lines
        if l.identification_status
        in {BOMLineIdentificationStatus.identified, BOMLineIdentificationStatus.partially_identified}
    ]
    assert len(identified) >= 1
    not_found = [
        l for l in analysis.lines if l.identification_status == BOMLineIdentificationStatus.not_found
    ]
    assert len(not_found) >= 1

    materials = analysis.materials_snapshot or {}
    assert "materials" in materials
    # Fraction-only synthetic materials → unknown absolute mass
    if materials["materials"]:
        assert materials["materials_with_unknown_quantity"] >= 1

    summary = analysis.summary_snapshot
    assert summary is not None
    assert "component_summary" in summary
    assert analysis.report_payload["schema_version"] == "recyclai-bom-report-v1"


def test_quantity_multiplication_declared_vs_estimated(db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    id_service = ComponentIdentificationService(db_session)
    component = id_service.register_component(
        part_number="MASS-TEST-1",
        manufacturer_name="Acme",
        is_synthetic_fixture=True,
    )
    map_and_persist_materials(
        db_session,
        component,
        [
            {"name": "Copper", "mass_value": "2.5", "unit": "g"},
            {"name": "Gold", "mass_value": "0.1", "unit": "g"},
        ],
        declaration_type="SYNTHETIC_FIXTURE_DECLARATION",
        evidence_type=EvidenceType.verified_dataset,
        document_reference="synthetic://mass-test",
    )
    # Attach an estimated row with different unit — must not merge with grams
    map_and_persist_materials(
        db_session,
        component,
        [{"name": "Copper", "mass_value": "1", "unit": "mg"}],
        declaration_type="ESTIMATE",
        evidence_type=EvidenceType.estimated_component_family,
        document_reference="synthetic://estimate",
    )
    # Force estimated status on last rows
    for mat in component.materials:
        if mat.unit == "mg":
            mat.estimation_status = EstimationStatus.estimated
            mat.confidence = ClaimVerificationLevel.estimated
    db_session.commit()

    bom = BOMAnalysisService(db_session)
    board = bom.create_board(name="Mass board")
    from app.db.models import (
        BOMAnalysis,
        BOMAnalysisStatus,
        BOMLine,
        BOMLineIdentificationStatus,
        BOMLineValidationStatus,
    )
    import uuid

    analysis = BOMAnalysis(
        id=uuid.uuid4(),
        board_id=board.id,
        analysis_status=BOMAnalysisStatus.imported,
        total_rows=1,
        valid_rows=1,
    )
    db_session.add(analysis)
    db_session.flush()
    line = BOMLine(
        id=uuid.uuid4(),
        analysis_id=analysis.id,
        component_id=component.id,
        row_number=2,
        original_part_number="MASS-TEST-1",
        normalized_part_number="MASSTEST1",
        manufacturer="Acme",
        quantity="3",
        quantity_value=3.0,
        identification_status=BOMLineIdentificationStatus.identified,
        validation_status=BOMLineValidationStatus.valid,
    )
    db_session.add(line)
    db_session.commit()

    result = aggregate_materials(db_session, [line])
    copper = next(m for m in result["materials"] if m["material_name"] == "Copper")
    declared_units = {v["unit"]: v["total"] for v in copper["declared_mass"]["values"]}
    estimated_units = {v["unit"]: v["total"] for v in copper["estimated_mass"]["values"]}
    assert declared_units.get("g") == 7.5  # 2.5 * 3
    assert estimated_units.get("mg") == 3.0  # 1 * 3
    assert "g" not in estimated_units or estimated_units.get("g") != declared_units.get("g")


def test_bom_api_flow(client: TestClient, db_session: Session) -> None:
    imported = client.post("/api/v1/materials/import")
    assert imported.status_code == 200

    with FIXTURE_CSV.open("rb") as handle:
        response = client.post(
            "/api/v1/bom/import",
            files={"file": ("synthetic_bom.csv", handle, "text/csv")},
            data={"board_name": "API Board", "auto_analyze": "false"},
        )
    assert response.status_code == 200
    body = response.json()
    analysis_id = body["id"]
    assert body["validation_report"]["invalid_rows"] >= 1

    validation = client.get(f"/api/v1/bom/{analysis_id}/validation")
    assert validation.status_code == 200
    assert validation.json()["total_rows"] >= 1

    analyzed = client.post(f"/api/v1/bom/{analysis_id}/analyze")
    assert analyzed.status_code == 200
    assert analyzed.json()["summary_snapshot"]["component_summary"]["total_bom_lines"] >= 1

    listed = client.get("/api/v1/bom")
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1

    lines = client.get(f"/api/v1/bom/{analysis_id}/lines")
    assert lines.status_code == 200
    assert len(lines.json()) >= 1

    materials = client.get(f"/api/v1/bom/{analysis_id}/materials")
    assert materials.status_code == 200

    summary = client.get(f"/api/v1/bom/{analysis_id}/summary")
    assert summary.status_code == 200
    assert "material_summary" in summary.json()

    # Resolve a not-found or ambiguous line if present
    detail = client.get(f"/api/v1/bom/{analysis_id}").json()
    unresolved = [
        l
        for l in detail["lines"]
        if l["identification_status"] in {"NOT_FOUND", "AMBIGUOUS"}
    ]
    if unresolved:
        line = unresolved[0]
        resolve = client.post(
            f"/api/v1/bom/{analysis_id}/resolve",
            json={
                "line_id": line["id"],
                "action": "mark_not_found",
                "notes": "Confirmed missing in synthetic fixture",
            },
        )
        assert resolve.status_code == 200
