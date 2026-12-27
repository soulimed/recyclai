"""Database integrity and reproducibility checks."""

from __future__ import annotations

import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.models import (
    BOMAnalysis,
    BOMAnalysisStatus,
    BOMLine,
    BOMLineIdentificationStatus,
    BOMLineValidationStatus,
    ComponentMassEvidence,
    ElectronicComponent,
    EvidenceType,
)
from app.modules.bom.service import BOMAnalysisService
from app.modules.composition.material_extraction import map_and_persist_materials
from app.modules.crm_srm.import_materials import import_materials
from app.modules.identification.service import ComponentIdentificationService
from app.modules.mass_estimation.service import MaterialEstimationService
from app.modules.reporting.service import ReportingService

DATASET = Path(__file__).resolve().parents[3] / "data" / "reference" / "materials_eu_2024_1252.json"


def test_idempotent_material_import(db_session: Session) -> None:
    first = import_materials(db_session, dataset_path=DATASET)
    second = import_materials(db_session, dataset_path=DATASET)
    # Second import must not explode; counts stable or skipped
    assert first is not None
    assert second is not None


def test_fk_tables_registered() -> None:
    tables = set(Base.metadata.tables)
    required = {
        "materials",
        "electronic_components",
        "bom_analyses",
        "bom_lines",
        "component_mass_evidence",
        "material_estimation_runs",
        "generated_reports",
        "assistant_conversations",
        "assistant_messages",
        "visual_boms",
    }
    missing = required - tables
    assert not missing, f"Missing tables: {missing}"


def test_estimation_reproducibility(db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    id_service = ComponentIdentificationService(db_session)
    component = id_service.register_component(
        part_number="INT-REP-1",
        manufacturer_name="Acme",
        is_synthetic_fixture=True,
    )
    map_and_persist_materials(
        db_session,
        component,
        [{"name": "Tin", "mass_fraction": "0.05", "unit": "fraction"}],
        declaration_type="SYNTHETIC_FIXTURE_DECLARATION",
        evidence_type=EvidenceType.verified_dataset,
        document_reference="synthetic://integrity",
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
    board = bom.create_board(name="Integrity")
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
    run1 = est.run_estimation(bom_analysis_id=analysis.id)
    run2 = est.run_estimation(bom_analysis_id=analysis.id)
    assert run1.methodology_version == run2.methodology_version
    assert run1.coverage == run2.coverage
    names1 = sorted(r.material_name for r in run1.results)
    names2 = sorted(r.material_name for r in run2.results)
    assert names1 == names2


def test_report_snapshot_reproducible_schema(db_session: Session) -> None:
    bom = BOMAnalysisService(db_session)
    board = bom.create_board(name="Snap")
    analysis = BOMAnalysis(
        id=uuid.uuid4(),
        board_id=board.id,
        analysis_status=BOMAnalysisStatus.completed,
        total_rows=0,
        valid_rows=0,
        invalid_rows=0,
        identified_components=0,
        unidentified_components=0,
    )
    db_session.add(analysis)
    db_session.commit()
    reporting = ReportingService(db_session)
    a = reporting.preview(report_type="bom_analysis", bom_analysis_id=analysis.id)
    b = reporting.preview(report_type="bom_analysis", bom_analysis_id=analysis.id)
    assert a["schema_version"] == b["schema_version"] == "recyclai-report-v1"
    assert a["source_ids"] == b["source_ids"]


def test_mass_history_preserved_on_update(db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    id_service = ComponentIdentificationService(db_session)
    component = id_service.register_component(
        part_number="MASS-HIST",
        manufacturer_name="Acme",
        is_synthetic_fixture=True,
    )
    est = MaterialEstimationService(db_session)
    first = est.add_component_mass(
        component.id,
        original_value="1",
        original_unit="g",
        source_type="VERIFIED_COMPONENT_WEIGHT",
        verification_status="VERIFIED",
    )
    second = est.add_component_mass(
        component.id,
        original_value="2",
        original_unit="g",
        source_type="MANUFACTURER_DATASHEET",
        verification_status="SOURCE_DECLARED",
    )
    rows = est.list_component_mass(component.id)
    assert len(rows) >= 2
    assert second.is_active is True
    assert sum(1 for r in rows if r.is_active) == 1
    # Prior evidence row still exists (history)
    assert any(r.id == first.id and not r.is_active for r in rows)


def test_deleting_estimation_run_does_not_delete_component(db_session: Session) -> None:
    """Ensure FK direction: results belong to runs; components remain independent."""
    import_materials(db_session, dataset_path=DATASET)
    id_service = ComponentIdentificationService(db_session)
    component = id_service.register_component(
        part_number="KEEP-ME",
        manufacturer_name="Acme",
        is_synthetic_fixture=True,
    )
    cid = component.id
    est = MaterialEstimationService(db_session)
    est.add_component_mass(
        component.id,
        original_value="1",
        original_unit="g",
        source_type="VERIFIED_COMPONENT_WEIGHT",
        verification_status="VERIFIED",
    )
    bom = BOMAnalysisService(db_session)
    board = bom.create_board(name="Del")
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
    # Delete results then run — component and mass evidence remain
    for r in list(run.results):
        db_session.delete(r)
    db_session.delete(run)
    db_session.commit()
    assert db_session.get(ElectronicComponent, cid) is not None
    assert (
        db_session.scalar(
            select(ComponentMassEvidence).where(ComponentMassEvidence.component_id == cid)
        )
        is not None
    )


def test_alembic_revision_chain_linear() -> None:
    versions = Path(__file__).resolve().parents[2] / "alembic" / "versions"
    files = sorted(versions.glob("*.py"))
    assert len(files) >= 10
    revisions = {}
    downs = {}
    for path in files:
        text_body = path.read_text(encoding="utf-8")
        rev = None
        down = None
        for line in text_body.splitlines():
            if line.startswith("revision:"):
                rev = line.split("=", 1)[1].strip().strip('"').strip("'")
            if line.startswith("down_revision:"):
                down = line.split("=", 1)[1].strip()
                if "None" in down:
                    down = None
                else:
                    down = down.strip('"').strip("'")
        assert rev
        revisions[rev] = path.name
        downs[rev] = down
    # Exactly one root
    roots = [r for r, d in downs.items() if d is None]
    assert len(roots) == 1
    # Walk chain to head without cycles
    seen = set()
    current = roots[0]
    while True:
        assert current not in seen
        seen.add(current)
        children = [r for r, d in downs.items() if d == current]
        if not children:
            break
        assert len(children) == 1, f"Branch at {current}: {children}"
        current = children[0]
    assert len(seen) == len(revisions)
    assert "0010_phase6b" in revisions
    assert "0011_phase7b" in revisions
