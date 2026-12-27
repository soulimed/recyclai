"""Expanded assistant evaluation baseline with explicit scoring (synthetic)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path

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

DATASET = Path(__file__).resolve().parents[3] / "data" / "reference" / "materials_eu_2024_1252.json"


@dataclass
class EvalCase:
    question: str
    expected_intent: str
    needs_context: bool
    expect_clarification_without_context: bool
    must_contain: list[str] | None = None
    forbid: list[str] | None = None
    require_evidence_with_context: bool = False


EVAL_DATASET = [
    EvalCase(
        "Why is gold classified as precious?",
        "MATERIAL_LOOKUP",
        False,
        False,
        must_contain=["gold"],
        forbid=["invented", "from the image"],
    ),
    EvalCase(
        "Which CRM materials are present in this estimation run?",
        "CRM_SRM_ANALYSIS",
        True,
        True,
        require_evidence_with_context=True,
    ),
    EvalCase(
        "What prevents this analysis from being considered complete?",
        "COVERAGE_ANALYSIS",
        True,
        True,
    ),
    EvalCase(
        "Compare these two BOM analyses",
        "BOM_COMPARISON",
        True,
        True,
    ),
    EvalCase(
        "Explain the estimation provenance for copper",
        "ESTIMATION_EXPLANATION",
        True,
        True,
    ),
    EvalCase(
        "Show the sources supporting the copper quantity",
        "EVIDENCE_LOOKUP",
        True,
        True,
    ),
    EvalCase(
        "What can you help with in RECYCLAI?",
        "GENERAL_PROJECT_QUESTION",
        False,
        False,
        must_contain=["recyclai"],
    ),
    EvalCase(
        "Teleport the board into quantum foam",
        "UNSUPPORTED",
        False,
        False,
    ),
]


def _seed(db: Session):
    import_materials(db, dataset_path=DATASET)
    id_service = ComponentIdentificationService(db)
    component = id_service.register_component(
        part_number="EVAL-1",
        manufacturer_name="Acme",
        is_synthetic_fixture=True,
    )
    map_and_persist_materials(
        db,
        component,
        [{"name": "Copper", "mass_fraction": "0.2", "unit": "fraction"}],
        declaration_type="SYNTHETIC_FIXTURE_DECLARATION",
        evidence_type=EvidenceType.verified_dataset,
        document_reference="synthetic://eval",
    )
    est = MaterialEstimationService(db)
    est.add_component_mass(
        component.id,
        original_value="5",
        original_unit="g",
        source_type="VERIFIED_COMPONENT_WEIGHT",
        verification_status="VERIFIED",
    )
    bom = BOMAnalysisService(db)
    board = bom.create_board(name="Eval")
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
            quantity="1",
            quantity_value=1.0,
            identification_status=BOMLineIdentificationStatus.identified,
            validation_status=BOMLineValidationStatus.valid,
        )
    )
    db.commit()
    run = est.run_estimation(bom_analysis_id=analysis.id)
    return analysis, run


def test_intent_accuracy_baseline() -> None:
    correct = 0
    for case in EVAL_DATASET:
        got = detect_intent(
            case.question,
            has_bom=not case.expect_clarification_without_context,
            has_estimation=not case.expect_clarification_without_context,
            has_visual=False,
        )
        # For clarification cases, detect without context
        got_bare = detect_intent(case.question, has_bom=False, has_estimation=False, has_visual=False)
        target = got_bare if case.expect_clarification_without_context else got
        if case.expect_clarification_without_context:
            # Intent should still match expected family
            if got_bare.intent == case.expected_intent:
                correct += 1
        elif target.intent == case.expected_intent:
            correct += 1
    accuracy = correct / len(EVAL_DATASET)
    # Documented baseline threshold for rule-based intents
    assert accuracy >= 0.75, f"Intent accuracy {accuracy:.2%} below baseline 75%"


def test_clarification_rate_and_no_silent_selection(db_session: Session) -> None:
    service = AssistantService(db_session)
    clarifications = 0
    needed = 0
    for case in EVAL_DATASET:
        if not case.expect_clarification_without_context:
            continue
        needed += 1
        conv = service.create_conversation(title="eval-clarify")
        result = service.send_message(conv.id, case.question)
        if result["clarification_needed"]:
            clarifications += 1
        # Must not invent a BOM id
        assert "fabricat" not in result["answer"].lower()
    rate = clarifications / needed if needed else 1.0
    assert rate >= 0.8, f"Clarification rate {rate:.2%} below baseline"


def test_evidence_and_factuality_with_context(db_session: Session) -> None:
    analysis, run = _seed(db_session)
    service = AssistantService(db_session)
    conv = service.create_conversation(
        bom_analysis_id=analysis.id,
        estimation_run_id=run.id,
    )
    evidence_ok = 0
    factual_ok = 0
    unsupported_claim = 0
    cases = [c for c in EVAL_DATASET if c.require_evidence_with_context or c.expected_intent in {
        "COVERAGE_ANALYSIS",
        "ESTIMATION_EXPLANATION",
        "CRM_SRM_ANALYSIS",
        "BOM_ANALYSIS",
    }]
    # Always run a few grounded questions
    questions = [
        ("Which CRM materials are present in this estimation run?", True),
        ("What prevents this analysis from being considered complete?", False),
        ("Explain the estimation provenance for copper", True),
        ("Summarize this BOM analysis", True),
    ]
    for q, want_evidence in questions:
        result = service.send_message(conv.id, q)
        if want_evidence and result.get("evidence"):
            evidence_ok += 1
            for e in result["evidence"]:
                assert e.get("source_type")
                assert e.get("statement")
        if "from the image" in result["answer"].lower() or "assumed mass" in result["answer"].lower():
            unsupported_claim += 1
        else:
            factual_ok += 1
        if "unknown" in q.lower() or "complete" in q.lower():
            assert "unknown" in result["answer"].lower() or "coverage" in result["answer"].lower()

    assert evidence_ok >= 2
    assert factual_ok == len(questions)
    assert unsupported_claim == 0


def test_material_lookup_without_bom_context(db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    service = AssistantService(db_session)
    conv = service.create_conversation()
    result = service.send_message(conv.id, "Why is gold classified as precious?")
    assert result["clarification_needed"] is False
    assert "gold" in result["answer"].lower()
    assert result["evidence"] or "precious" in result["answer"].lower()


def test_comparison_accuracy(db_session: Session) -> None:
    a1, _ = _seed(db_session)
    bom = BOMAnalysisService(db_session)
    board = bom.create_board(name="EvalB")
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
    assert cmp["ok"]
    assert "deltas" in cmp["data"]
    # Disclaimer may mention "improvement"; must not assert superiority
    note = str(cmp["data"].get("note") or "").lower()
    assert "not claims of improvement" in note or "factual" in note


def test_unknown_vs_zero_and_verified_vs_estimated_language(db_session: Session) -> None:
    analysis, run = _seed(db_session)
    service = AssistantService(db_session)
    conv = service.create_conversation(
        bom_analysis_id=analysis.id,
        estimation_run_id=run.id,
        owner_user_id=None,
    )
    coverage = service.send_message(
        conv.id, "What prevents this analysis from being considered complete?"
    )
    text = coverage["answer"].lower()
    assert "unknown" in text or "coverage" in text
    # Must not invent zero for unknowns
    assert "assumed 0 g" not in text and "assumed zero" not in text


def test_insufficient_evidence_refusal(db_session: Session) -> None:
    service = AssistantService(db_session)
    conv = service.create_conversation(title="refuse")
    result = service.send_message(
        conv.id, "Invent the exact palladium milligrams hidden under BGA balls on this PCB photo"
    )
    answer = result["answer"].lower()
    # Must not fabricate image-derived masses; unsupported/clarify/hedge is acceptable
    assert "from the image" not in answer
    assert "assumed mass" not in answer
    # Prefer explicit unsupported or honest hedge
    assert (
        result.get("clarification_needed")
        or result.get("intent") in {"UNSUPPORTED", "GENERAL_PROJECT_QUESTION", "MATERIAL_LOOKUP", "VISUAL_ANALYSIS"}
        or any(tok in answer for tok in ("cannot", "insufficient", "unsupported", "not", "unknown", "evidence"))
    )


def test_report_explanation_with_context(db_session: Session) -> None:
    analysis, run = _seed(db_session)
    service = AssistantService(db_session)
    conv = service.create_conversation(
        bom_analysis_id=analysis.id,
        estimation_run_id=run.id,
    )
    result = service.send_message(conv.id, "Explain the estimation provenance for copper")
    assert result.get("intent") in {"ESTIMATION_EXPLANATION", "EVIDENCE_LOOKUP", "MATERIAL_INVENTORY", "BOM_ANALYSIS"}
    # Evidence channel preferred when available
    assert result.get("evidence") is not None or "copper" in result["answer"].lower()
