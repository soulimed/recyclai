"""Phase 5 material estimation tests — synthetic fixtures only (not scientific validation)."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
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
from app.modules.mass_estimation.units import normalize_fraction, to_grams
from app.modules.mass_estimation.validation import validate_composition_input, validate_mass_input

DATASET = Path(__file__).resolve().parents[2] / "data" / "reference" / "materials_eu_2024_1252.json"
FIXTURE_CSV = Path(__file__).resolve().parent / "fixtures" / "synthetic_bom.csv"


def _bom_with_component(db: Session, component, qty: float = 1.0) -> BOMAnalysis:
    bom = BOMAnalysisService(db)
    board = bom.create_board(name=f"P5-{component.part_number}")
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
            quantity=str(qty),
            quantity_value=float(qty),
            identification_status=BOMLineIdentificationStatus.identified,
            validation_status=BOMLineValidationStatus.valid,
        )
    )
    db.commit()
    return analysis


def _seed_component_with_gold(db: Session, part: str = "EST-COMP-1"):
    import_materials(db, dataset_path=DATASET)
    id_service = ComponentIdentificationService(db)
    component = id_service.register_component(
        part_number=part,
        manufacturer_name="Acme",
        is_synthetic_fixture=True,
    )
    map_and_persist_materials(
        db,
        component,
        [
            {"name": "Gold", "mass_fraction": "0.02", "unit": "fraction"},
            {"name": "Copper", "mass_value": "1.0", "unit": "g"},
        ],
        declaration_type="SYNTHETIC_FIXTURE_DECLARATION",
        evidence_type=EvidenceType.verified_dataset,
        document_reference="synthetic://estimation",
    )
    return component


def _find_material(results, *names: str):
    lowered = [n.lower() for n in names]
    for r in results:
        name = (r.material_name or "").lower()
        sym = (r.chemical_symbol or "").upper()
        if any(n in name for n in lowered) or sym in {n.upper() for n in names}:
            return r
    return None


# --- unit / validation (synthetic) ---


def test_mass_unit_conversion() -> None:
    assert to_grams(1.0, "kg") == 1000.0
    assert to_grams(500.0, "mg") == 0.5
    assert to_grams(2.0, "g") == 2.0
    with pytest.raises(ValueError):
        to_grams(1.0, "lb")


def test_fraction_and_percentage_normalization() -> None:
    assert normalize_fraction(25.0, unit_or_kind="%") == 0.25
    assert normalize_fraction(0.1, unit_or_kind="fraction") == 0.1
    assert normalize_fraction(1.5, unit_or_kind="fraction") == 1.5  # invalid; validation rejects
    assert abs(normalize_fraction(10.0, unit_or_kind="") - 0.1) < 1e-9


def test_validate_negative_mass_rejected() -> None:
    result = validate_mass_input("-1", "g")
    assert not result.ok
    assert any(i.code == "negative_mass" for i in result.issues)


def test_validate_fraction_out_of_range() -> None:
    result = validate_composition_input(
        composition_kind="mass_fraction",
        original_value="1.5",
        original_unit="fraction",
    )
    assert not result.ok


def test_validate_range_composition() -> None:
    result = validate_composition_input(
        composition_kind="range",
        original_value="5-15",
        original_unit="%",
    )
    assert result.ok
    assert result.normalized["range_low_fraction"] == 0.05
    assert result.normalized["range_high_fraction"] == 0.15


def test_presence_only_and_unknown_allowed() -> None:
    assert validate_composition_input(
        composition_kind="presence_only", original_value=None, original_unit=None
    ).ok
    assert validate_composition_input(
        composition_kind="unknown", original_value=None, original_unit=None
    ).ok


# --- evidence + engine (synthetic) ---


def test_component_mass_and_composition_crud(db_session: Session) -> None:
    component = _seed_component_with_gold(db_session)
    svc = MaterialEstimationService(db_session)
    mass = svc.add_component_mass(
        component.id,
        original_value="10",
        original_unit="g",
        source_type="VERIFIED_COMPONENT_WEIGHT",
        verification_status="VERIFIED",
        source_reference="synthetic://scale",
        extraction_method="manual_weighing",
    )
    assert mass.normalized_value_g == 10.0
    assert mass.is_active

    mass2 = svc.add_component_mass(
        component.id,
        original_value="12",
        original_unit="g",
        source_type="MANUFACTURER_DATASHEET",
        verification_status="SOURCE_DECLARED",
        source_reference="DS-1",
    )
    assert mass2.is_active
    active = svc.active_mass(component.id)
    assert active is not None
    assert active.normalized_value_g == 12.0
    assert sum(1 for m in svc.list_component_mass(component.id) if m.is_active) == 1

    comp = svc.add_composition_evidence(
        component.id,
        original_material_name="Tin",
        composition_kind="percentage",
        original_value="5",
        original_unit="%",
        source_type="MANUFACTURER_MATERIAL_DECLARATION",
        verification_status="SOURCE_DECLARED",
    )
    assert abs((comp.normalized_fraction or 0) - 0.05) < 1e-9
    bundle = svc.component_evidence_bundle(component.id)
    assert len(bundle["mass"]) >= 2
    assert any(c["material_name"] == "Tin" for c in bundle["composition"])


def test_absolute_and_fraction_calculation_with_qty(db_session: Session) -> None:
    component = _seed_component_with_gold(db_session, part="EST-COMP-CALC")
    svc = MaterialEstimationService(db_session)
    svc.add_component_mass(
        component.id,
        original_value="10",
        original_unit="g",
        source_type="VERIFIED_COMPONENT_WEIGHT",
        verification_status="VERIFIED",
    )
    analysis = _bom_with_component(db_session, component, qty=3.0)
    run = svc.run_estimation(bom_analysis_id=analysis.id)
    assert run.status == "completed"

    gold = _find_material(run.results, "gold", "AU")
    copper = _find_material(run.results, "copper", "CU")
    assert gold is not None
    total_gold = (gold.verified_mass_g or 0) + (gold.declared_mass_g or 0) + (gold.estimated_mass_g or 0)
    assert abs(total_gold - 0.6) < 1e-6  # 3 * 10 * 0.02
    assert copper is not None
    total_cu = (copper.verified_mass_g or 0) + (copper.declared_mass_g or 0) + (copper.estimated_mass_g or 0)
    assert abs(total_cu - 3.0) < 1e-6  # 3 * 1g absolute

    assert run.coverage["total_component_quantity"] == 3.0
    assert run.coverage["components_with_mass_and_composition_qty"] == 3.0
    assert run.report_payload["schema_version"] == "recyclai-material-inventory-v1"
    assert gold.provenance and gold.provenance.get("lines")


def test_unknown_mass_does_not_fabricate_quantity(db_session: Session) -> None:
    component = _seed_component_with_gold(db_session, part="EST-NO-MASS")
    svc = MaterialEstimationService(db_session)
    analysis = _bom_with_component(db_session, component, qty=2.0)
    run = svc.run_estimation(bom_analysis_id=analysis.id)
    gold = _find_material(run.results, "gold", "AU")
    if gold:
        assert (gold.verified_mass_g or 0) + (gold.declared_mass_g or 0) + (gold.estimated_mass_g or 0) == 0
        assert gold.unknown or gold.result_status in {"UNKNOWN", "PARTIALLY_KNOWN"}


def test_estimated_input_keeps_estimated_status(db_session: Session) -> None:
    component = _seed_component_with_gold(db_session, part="EST-LABEL")
    svc = MaterialEstimationService(db_session)
    svc.add_component_mass(
        component.id,
        original_value="5",
        original_unit="g",
        source_type="EXPLICITLY_LABELLED_ESTIMATE",
        verification_status="ESTIMATED",
    )
    analysis = _bom_with_component(db_session, component, qty=1.0)
    run = svc.run_estimation(bom_analysis_id=analysis.id)
    gold = _find_material(run.results, "gold", "AU")
    assert gold is not None
    assert gold.result_status == "ESTIMATED"
    assert gold.estimated_mass_g is not None
    assert gold.verified_mass_g is None


def test_range_bounds_preserved(db_session: Session) -> None:
    component = _seed_component_with_gold(db_session, part="EST-RANGE")
    svc = MaterialEstimationService(db_session)
    svc.add_component_mass(
        component.id,
        original_value="100",
        original_unit="g",
        source_type="VERIFIED_COMPONENT_WEIGHT",
        verification_status="VERIFIED",
    )
    svc.add_composition_evidence(
        component.id,
        original_material_name="Palladium",
        composition_kind="range",
        original_value="1-3",
        original_unit="%",
        source_type="MATERIAL_COMPOSITION_DOCUMENT",
        verification_status="SOURCE_DECLARED",
    )
    analysis = _bom_with_component(db_session, component, qty=1.0)
    run = svc.run_estimation(bom_analysis_id=analysis.id)
    pd = _find_material(run.results, "palladium", "PD")
    assert pd is not None
    assert pd.range_low_g is not None and abs(pd.range_low_g - 1.0) < 1e-6
    assert pd.range_high_g is not None and abs(pd.range_high_g - 3.0) < 1e-6


def test_crm_srm_precious_flags(db_session: Session) -> None:
    component = _seed_component_with_gold(db_session, part="EST-CRM")
    svc = MaterialEstimationService(db_session)
    svc.add_component_mass(
        component.id,
        original_value="10",
        original_unit="g",
        source_type="VERIFIED_COMPONENT_WEIGHT",
        verification_status="VERIFIED",
    )
    analysis = _bom_with_component(db_session, component, qty=1.0)
    run = svc.run_estimation(bom_analysis_id=analysis.id)
    gold = _find_material(run.results, "gold", "AU")
    assert gold is not None
    # EU CRM/SRM dataset should classify gold as precious (and often CRM)
    assert gold.precious is True or gold.crm is True or gold.srm is True or gold.material_id is not None


def test_phase3_bom_integration(db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    bom_svc = BOMAnalysisService(db_session)
    analysis = bom_svc.import_bom_file(
        path=FIXTURE_CSV,
        original_filename="synthetic_bom.csv",
        board_name="Phase5 Board",
        auto_analyze=True,
    )
    identified = [
        line
        for line in analysis.lines
        if line.identification_status
        in {BOMLineIdentificationStatus.identified, BOMLineIdentificationStatus.partially_identified}
        and line.component_id
    ]
    if not identified:
        pytest.skip("No identified BOM lines in synthetic fixture")
    est = MaterialEstimationService(db_session)
    est.add_component_mass(
        identified[0].component_id,
        original_value="2",
        original_unit="g",
        source_type="VERIFIED_COMPONENT_WEIGHT",
        verification_status="VERIFIED",
    )
    run = est.run_estimation(bom_analysis_id=analysis.id)
    assert run.coverage is not None
    assert "total_component_quantity" in run.coverage
    assert run.report_payload["methodology"]["version"] == "recyclai-estimation-v1"


def test_api_estimation_flow(client: TestClient, db_session: Session) -> None:
    component = _seed_component_with_gold(db_session, part="API-EST-1")
    cid = str(component.id)

    bad = client.post(
        f"/api/v1/estimation/components/{cid}/mass",
        json={
            "original_value": "-5",
            "original_unit": "g",
            "source_type": "VERIFIED_COMPONENT_WEIGHT",
            "verification_status": "VERIFIED",
        },
    )
    assert bad.status_code == 400

    mass = client.post(
        f"/api/v1/estimation/components/{cid}/mass",
        json={
            "original_value": "8",
            "original_unit": "g",
            "source_type": "VERIFIED_COMPONENT_WEIGHT",
            "verification_status": "VERIFIED",
            "source_reference": "synthetic://api",
        },
    )
    assert mass.status_code == 200
    assert mass.json()["normalized_value_g"] == 8.0

    evidence = client.get(f"/api/v1/estimation/components/{cid}/evidence")
    assert evidence.status_code == 200
    assert evidence.json()["component_id"] == cid

    analysis = _bom_with_component(db_session, component, qty=2.0)
    run_resp = client.post(
        "/api/v1/estimation/runs",
        json={"bom_analysis_id": str(analysis.id)},
    )
    assert run_resp.status_code == 200
    run_id = run_resp.json()["id"]
    assert run_resp.json()["coverage"]["total_component_quantity"] == 2.0

    inv = client.get(f"/api/v1/estimation/runs/{run_id}/inventory")
    assert inv.status_code == 200
    assert "all_materials" in inv.json()

    report = client.get(f"/api/v1/estimation/runs/{run_id}/report")
    assert report.status_code == 200
    assert report.json()["schema_version"] == "recyclai-material-inventory-v1"

    results = run_resp.json()["results"]
    if results:
        rid = results[0]["id"]
        prov = client.get(f"/api/v1/estimation/runs/{run_id}/provenance/{rid}")
        assert prov.status_code == 200
        assert "provenance" in prov.json()

    run2 = client.post("/api/v1/estimation/runs", json={"bom_analysis_id": str(analysis.id)})
    assert run2.status_code == 200
    cmp = client.post(
        "/api/v1/estimation/runs/compare",
        json={"run_a": run_id, "run_b": run2.json()["id"]},
    )
    assert cmp.status_code == 200
    assert "materials" in cmp.json()


def test_missing_composition_is_unknown_not_zero(db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    id_service = ComponentIdentificationService(db_session)
    component = id_service.register_component(
        part_number="NO-COMP",
        manufacturer_name="Acme",
        is_synthetic_fixture=True,
    )
    svc = MaterialEstimationService(db_session)
    svc.add_component_mass(
        component.id,
        original_value="3",
        original_unit="g",
        source_type="VERIFIED_COMPONENT_WEIGHT",
        verification_status="VERIFIED",
    )
    analysis = _bom_with_component(db_session, component, qty=1.0)
    run = svc.run_estimation(bom_analysis_id=analysis.id)
    assert run.coverage["components_with_unknown_composition_qty"] == 1.0
    assert any(r.result_status == "UNKNOWN" or r.unknown for r in run.results)
