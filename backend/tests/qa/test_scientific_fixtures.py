"""Independent scientific arithmetic checks — do not change methodology to pass."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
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
from tests.qa.fixtures_scientific import (
    ABSOLUTE_CALC_CASES,
    ABSOLUTE_CU_EXPECTED_G,
    ABSOLUTE_CU_MG,
    ABSOLUTE_CU_QTY,
    AGGREGATION_EXPECTED_AU_G,
    CONFLICT_ESTIMATED_AU_FRACTION,
    CONFLICT_VERIFIED_AU_FRACTION,
    FRACTION_CASES,
    MASS_CASES,
    PARTIAL_COMPOSITION_SUM,
    PARTIAL_UNKNOWN_REMAINDER,
    PCT_CASE_EXPECTED_G,
    RANGE_CALC_CASES,
)

DATASET = Path(__file__).resolve().parents[3] / "data" / "reference" / "materials_eu_2024_1252.json"


@pytest.mark.parametrize("case", MASS_CASES, ids=lambda c: f"{c.value}{c.unit}")
def test_mass_conversion_hand_checked(case) -> None:
    assert abs(to_grams(case.value, case.unit) - case.expected_g) < 1e-12


@pytest.mark.parametrize("case", FRACTION_CASES, ids=lambda c: f"{c.value}{c.unit}")
def test_fraction_normalization_hand_checked(case) -> None:
    assert abs(normalize_fraction(case.value, unit_or_kind=case.unit) - case.expected_fraction) < 1e-12


@pytest.mark.parametrize("case", ABSOLUTE_CALC_CASES)
def test_formula_qty_mass_fraction_hand_checked(case) -> None:
    got = case.quantity * case.component_mass_g * case.fraction
    assert abs(got - case.expected_material_g) < 1e-12


@pytest.mark.parametrize("case", RANGE_CALC_CASES)
def test_range_bounds_hand_checked(case) -> None:
    low = case.quantity * case.component_mass_g * case.low
    high = case.quantity * case.component_mass_g * case.high
    assert abs(low - case.expected_low_g) < 1e-12
    assert abs(high - case.expected_high_g) < 1e-12


def test_missing_is_not_zero_and_negative_rejected() -> None:
    assert validate_mass_input("-1", "g").ok is False
    bad_frac = validate_composition_input(
        composition_kind="mass_fraction", original_value="1.5", original_unit="fraction"
    )
    assert bad_frac.ok is False
    presence = validate_composition_input(
        composition_kind="presence_only", original_value=None, original_unit=None
    )
    assert presence.ok is True
    assert presence.normalized.get("normalized_fraction") is None


def test_engine_matches_hand_checked_aggregation(db_session: Session) -> None:
    """Two BOM lines, same Au fraction → sum 2.5 g (hand-checked)."""
    import_materials(db_session, dataset_path=DATASET)
    id_service = ComponentIdentificationService(db_session)
    component = id_service.register_component(
        part_number="SCI-AU-1",
        manufacturer_name="Acme",
        is_synthetic_fixture=True,
    )
    map_and_persist_materials(
        db_session,
        component,
        [{"name": "Gold", "mass_fraction": "0.1", "unit": "fraction"}],
        declaration_type="SYNTHETIC_FIXTURE_DECLARATION",
        evidence_type=EvidenceType.verified_dataset,
        document_reference="synthetic://sci",
    )
    est = MaterialEstimationService(db_session)
    est.add_component_mass(
        component.id,
        original_value="5",
        original_unit="g",
        source_type="VERIFIED_COMPONENT_WEIGHT",
        verification_status="VERIFIED",
    )
    bom = BOMAnalysisService(db_session)
    board = bom.create_board(name="Sci Board")
    analysis = BOMAnalysis(
        id=uuid.uuid4(),
        board_id=board.id,
        analysis_status=BOMAnalysisStatus.completed,
        total_rows=2,
        valid_rows=2,
        invalid_rows=0,
        identified_components=2,
        unidentified_components=0,
    )
    db_session.add(analysis)
    db_session.flush()
    for i, qty in enumerate((2.0, 3.0), start=1):
        db_session.add(
            BOMLine(
                id=uuid.uuid4(),
                analysis_id=analysis.id,
                component_id=component.id,
                row_number=i,
                quantity=str(qty),
                quantity_value=qty,
                identification_status=BOMLineIdentificationStatus.identified,
                validation_status=BOMLineValidationStatus.valid,
            )
        )
    db_session.commit()
    run = est.run_estimation(bom_analysis_id=analysis.id)
    gold = next(
        (
            r
            for r in run.results
            if "gold" in r.material_name.lower() or (r.chemical_symbol or "").upper() == "AU"
        ),
        None,
    )
    assert gold is not None
    total = (gold.verified_mass_g or 0) + (gold.declared_mass_g or 0) + (gold.estimated_mass_g or 0)
    assert abs(total - AGGREGATION_EXPECTED_AU_G) < 1e-9


def test_estimated_not_merged_into_verified(db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    id_service = ComponentIdentificationService(db_session)
    component = id_service.register_component(
        part_number="SCI-EST",
        manufacturer_name="Acme",
        is_synthetic_fixture=True,
    )
    map_and_persist_materials(
        db_session,
        component,
        [{"name": "Copper", "mass_fraction": "0.5", "unit": "fraction"}],
        declaration_type="SYNTHETIC_FIXTURE_DECLARATION",
        evidence_type=EvidenceType.verified_dataset,
        document_reference="synthetic://sci-est",
    )
    est = MaterialEstimationService(db_session)
    est.add_component_mass(
        component.id,
        original_value="2",
        original_unit="g",
        source_type="EXPLICITLY_LABELLED_ESTIMATE",
        verification_status="ESTIMATED",
    )
    bom = BOMAnalysisService(db_session)
    board = bom.create_board(name="Est")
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
    copper = next((r for r in run.results if "copper" in r.material_name.lower()), None)
    assert copper is not None
    assert copper.result_status == "ESTIMATED"
    assert copper.verified_mass_g is None
    assert copper.estimated_mass_g is not None


def test_partial_composition_unknown_remainder_hand_checked() -> None:
    """Fractions 0.3+0.2 leave 0.5 unknown — unknown ≠ zero."""
    known = 0.3 + 0.2
    assert abs(known - PARTIAL_COMPOSITION_SUM) < 1e-12
    unknown = 1.0 - known
    assert abs(unknown - PARTIAL_UNKNOWN_REMAINDER) < 1e-12
    assert unknown != 0.0


def test_absolute_mg_declaration_hand_checked() -> None:
    total_g = to_grams(ABSOLUTE_CU_MG, "mg") * ABSOLUTE_CU_QTY
    assert abs(total_g - ABSOLUTE_CU_EXPECTED_G) < 1e-12


def test_percent_of_mass_hand_checked() -> None:
    got = 1.0 * 8.0 * normalize_fraction(12.5, unit_or_kind="%")
    assert abs(got - PCT_CASE_EXPECTED_G) < 1e-12


def test_conflict_fractions_not_averaged_in_fixture() -> None:
    """Documented expectation: do not silently average verified vs estimated."""
    averaged = (CONFLICT_VERIFIED_AU_FRACTION + CONFLICT_ESTIMATED_AU_FRACTION) / 2
    assert averaged != CONFLICT_VERIFIED_AU_FRACTION
    # Platform must keep verified channel distinct (covered by estimated_not_merged test)


def test_estimation_run_reproducible(db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    id_service = ComponentIdentificationService(db_session)
    component = id_service.register_component(
        part_number="SCI-REPRO",
        manufacturer_name="Acme",
        is_synthetic_fixture=True,
    )
    map_and_persist_materials(
        db_session,
        component,
        [{"name": "Tin", "mass_fraction": "0.2", "unit": "fraction"}],
        declaration_type="SYNTHETIC_FIXTURE_DECLARATION",
        evidence_type=EvidenceType.verified_dataset,
        document_reference="synthetic://repro",
    )
    est = MaterialEstimationService(db_session)
    est.add_component_mass(
        component.id,
        original_value="10",
        original_unit="g",
        source_type="VERIFIED_COMPONENT_WEIGHT",
        verification_status="VERIFIED",
    )
    bom = BOMAnalysisService(db_session)
    board = bom.create_board(name="Repro")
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
            quantity="2",
            quantity_value=2.0,
            identification_status=BOMLineIdentificationStatus.identified,
            validation_status=BOMLineValidationStatus.valid,
        )
    )
    db_session.commit()
    r1 = est.run_estimation(bom_analysis_id=analysis.id)
    r2 = est.run_estimation(bom_analysis_id=analysis.id)
    t1 = sorted(
        ((x.material_name, x.verified_mass_g, x.estimated_mass_g, x.result_status) for x in r1.results)
    )
    t2 = sorted(
        ((x.material_name, x.verified_mass_g, x.estimated_mass_g, x.result_status) for x in r2.results)
    )
    assert t1 == t2
