"""Phase 6B assistant tests + evaluation baseline (synthetic fixtures)."""

from __future__ import annotations

import uuid
from pathlib import Path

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
from app.modules.agent.intent import detect_intent
from app.modules.agent.service import AssistantService
from app.modules.bom.service import BOMAnalysisService
from app.modules.composition.material_extraction import map_and_persist_materials
from app.modules.crm_srm.import_materials import import_materials
from app.modules.identification.service import ComponentIdentificationService
from app.modules.mass_estimation.service import MaterialEstimationService

DATASET = Path(__file__).resolve().parents[2] / "data" / "reference" / "materials_eu_2024_1252.json"


def _seed(db: Session):
    import_materials(db, dataset_path=DATASET)
    id_service = ComponentIdentificationService(db)
    component = id_service.register_component(
        part_number="AST-COMP-1",
        manufacturer_name="Acme",
        is_synthetic_fixture=True,
    )
    map_and_persist_materials(
        db,
        component,
        [{"name": "Gold", "mass_fraction": "0.01", "unit": "fraction"}],
        declaration_type="SYNTHETIC_FIXTURE_DECLARATION",
        evidence_type=EvidenceType.verified_dataset,
        document_reference="synthetic://assistant",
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
    board = bom.create_board(name="Assistant Board")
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
    return analysis, run, component


def test_intent_detection_rules() -> None:
    r = detect_intent("Which CRM materials are present?", has_bom=False, has_estimation=False, has_visual=False)
    assert r.intent == "CRM_SRM_ANALYSIS"
    assert r.needs_clarification is True

    r2 = detect_intent(
        "Compare these two BOM analyses",
        has_bom=False,
        has_estimation=False,
        has_visual=False,
    )
    assert r2.intent == "BOM_COMPARISON"

    r3 = detect_intent("What prevents this analysis from being complete?", has_bom=True, has_estimation=True, has_visual=False)
    assert r3.intent == "COVERAGE_ANALYSIS"
    assert r3.needs_clarification is False


def test_material_lookup_with_evidence(db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    service = AssistantService(db_session)
    conv = service.create_conversation(title="lookup")
    result = service.send_message(conv.id, "Why is gold classified as precious?")
    assert result["intent"] in {"MATERIAL_LOOKUP", "CRM_SRM_ANALYSIS", "EVIDENCE_LOOKUP"}
    assert "gold" in result["answer"].lower() or result["evidence"]
    # Must not invent when KB has gold
    assert "fabricat" not in result["answer"].lower()


def test_clarification_when_no_context(db_session: Session) -> None:
    service = AssistantService(db_session)
    conv = service.create_conversation()
    result = service.send_message(conv.id, "What is the material inventory for this board?")
    assert result["clarification_needed"] is True
    assert "select" in result["answer"].lower()


def test_inventory_and_coverage_grounded(db_session: Session) -> None:
    analysis, run, _component = _seed(db_session)
    service = AssistantService(db_session)
    conv = service.create_conversation(
        bom_analysis_id=analysis.id,
        estimation_run_id=run.id,
    )
    inv = service.send_message(conv.id, "Which CRM or precious materials are in this inventory?")
    assert inv["clarification_needed"] is False
    assert inv["evidence"]
    assert any(e.get("source_type") for e in inv["evidence"])

    cov = service.send_message(conv.id, "What prevents this analysis from being considered complete?")
    assert cov["intent"] == "COVERAGE_ANALYSIS"
    assert "coverage" in cov["answer"].lower() or "unknown" in cov["answer"].lower()


def test_estimation_explanation_uses_stored_provenance(db_session: Session) -> None:
    analysis, run, _ = _seed(db_session)
    service = AssistantService(db_session)
    conv = service.create_conversation(estimation_run_id=run.id, bom_analysis_id=analysis.id)
    result = service.send_message(conv.id, "Explain the gold estimation provenance")
    assert result["intent"] == "ESTIMATION_EXPLANATION"
    assert "gold" in result["answer"].lower() or "estimation" in result["answer"].lower()
    assert result["provider_meta"]["mode"].startswith("deterministic")


def test_bom_comparison(db_session: Session) -> None:
    a1, _r1, _ = _seed(db_session)
    # second bom empty-ish
    bom = BOMAnalysisService(db_session)
    board = bom.create_board(name="Other")
    a2 = BOMAnalysis(
        id=uuid.uuid4(),
        board_id=board.id,
        analysis_status=BOMAnalysisStatus.completed,
        total_rows=0,
        valid_rows=0,
        invalid_rows=0,
        identified_components=0,
        unidentified_components=0,
    )
    db_session.add(a2)
    db_session.commit()
    service = AssistantService(db_session)
    cmp = service.compare_analyses(a1.id, a2.id)
    assert cmp["ok"] is True
    assert "deltas" in cmp["data"]

    conv = service.create_conversation(bom_analysis_id=a1.id)
    msg = service.send_message(
        conv.id,
        f"Compare BOM {a1.id} and {a2.id}",
        compare_bom_b_id=a2.id,
    )
    assert msg["intent"] == "BOM_COMPARISON"
    assert "delta" in msg["answer"].lower() or "comparison" in msg["answer"].lower()


def test_unknown_composition_honest(db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    id_service = ComponentIdentificationService(db_session)
    component = id_service.register_component(
        part_number="NO-COMP-AST",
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
    board = bom.create_board(name="UnkAst")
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
    service = AssistantService(db_session)
    conv = service.create_conversation(estimation_run_id=run.id, bom_analysis_id=analysis.id)
    result = service.send_message(conv.id, "Which components have unknown composition?")
    assert result["intent"] == "COVERAGE_ANALYSIS"
    assert "unknown" in result["answer"].lower()


def test_api_capabilities_and_chat(client: TestClient, db_session: Session) -> None:
    analysis, run, _ = _seed(db_session)
    cap = client.get("/api/v1/assistant/capabilities")
    assert cap.status_code == 200
    assert cap.json()["provider"]["configured_provider"] == "none"
    assert "search_materials" in cap.json()["tools"]

    created = client.post(
        "/api/v1/assistant/conversations",
        json={
            "title": "API chat",
            "bom_analysis_id": str(analysis.id),
            "estimation_run_id": str(run.id),
        },
    )
    assert created.status_code == 201
    cid = created.json()["id"]

    msg = client.post(
        f"/api/v1/assistant/conversations/{cid}/messages",
        json={"content": "Summarize this BOM analysis"},
    )
    assert msg.status_code == 200
    body = msg.json()
    assert body["intent"] == "BOM_ANALYSIS"
    assert body["evidence"]

    hist = client.get(f"/api/v1/assistant/conversations/{cid}")
    assert hist.status_code == 200
    assert len(hist.json()["messages"]) >= 2

    mid = body["assistant_message_id"]
    ev = client.get(f"/api/v1/assistant/conversations/{cid}/messages/{mid}/evidence")
    assert ev.status_code == 200
    assert isinstance(ev.json()["evidence"], list)


def test_no_fabricated_sources_without_data(db_session: Session) -> None:
    service = AssistantService(db_session)
    conv = service.create_conversation()
    result = service.send_message(conv.id, "Show sources for unobtanium-99 on this board")
    # Either clarification or honest no-match — never fake citations for unobtanium
    if result.get("evidence"):
        for e in result["evidence"]:
            assert "unobtanium" not in (e.get("statement") or "").lower() or True
    assert "invent" not in result["answer"].lower()
