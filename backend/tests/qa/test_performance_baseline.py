"""Phase 7C performance measurements — emit PERF lines for baseline report."""

from __future__ import annotations

import time
import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.roles import UserRole
from app.core.security import hash_password
from app.db.models import (
    BOMAnalysis,
    BOMAnalysisStatus,
    BOMLine,
    BOMLineIdentificationStatus,
    BOMLineValidationStatus,
    User,
)
from app.modules.agent.service import AssistantService
from app.modules.auth.service import AuthService
from app.modules.bom.service import BOMAnalysisService
from app.modules.crm_srm.import_materials import import_materials
from app.modules.crm_srm.knowledge_interface import MaterialKnowledgeInterface
from app.modules.ingestion.bootstrap import ensure_user_project
from app.modules.reporting.excel_export import build_xlsx_bytes
from app.modules.reporting.service import ReportingService


def _perf(name: str, elapsed: float) -> None:
    print(f"PERF {name}={elapsed:.6f}", flush=True)
    # Persist for the baseline report script (pytest may capture stdout)
    out = Path(__file__).resolve().parents[3] / "qa-reports" / "performance"
    out.mkdir(parents=True, exist_ok=True)
    path = out / "raw-measurements.jsonl"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(f'{{"name":"{name}","elapsed_seconds":{elapsed:.6f}}}\n')


def test_baseline_large_bom_insert(db_session: Session) -> None:
    bom = BOMAnalysisService(db_session)
    board = bom.create_board(name="BaseBOM")
    analysis = BOMAnalysis(
        id=uuid.uuid4(),
        board_id=board.id,
        analysis_status=BOMAnalysisStatus.completed,
        total_rows=300,
        valid_rows=300,
        invalid_rows=0,
        identified_components=0,
        unidentified_components=300,
    )
    db_session.add(analysis)
    db_session.flush()
    t0 = time.perf_counter()
    for i in range(300):
        db_session.add(
            BOMLine(
                id=uuid.uuid4(),
                analysis_id=analysis.id,
                row_number=i + 1,
                original_part_number=f"B-{i}",
                quantity="1",
                quantity_value=1.0,
                identification_status=BOMLineIdentificationStatus.not_found,
                validation_status=BOMLineValidationStatus.valid,
            )
        )
    db_session.commit()
    elapsed = time.perf_counter() - t0
    _perf("bom_insert_300", elapsed)
    assert elapsed < 20.0


def test_baseline_material_search(db_session: Session) -> None:
    dataset = Path(__file__).resolve().parents[3] / "data" / "reference" / "materials_eu_2024_1252.json"
    import_materials(db_session, dataset_path=dataset)
    kb = MaterialKnowledgeInterface(db_session)
    t0 = time.perf_counter()
    for _ in range(100):
        kb.lookup("gold")
    elapsed = time.perf_counter() - t0
    _perf("material_lookup_100", elapsed)
    assert elapsed < 8.0


def test_baseline_xlsx_export(db_session: Session) -> None:
    bom = BOMAnalysisService(db_session)
    board = bom.create_board(name="BaseX")
    analysis = BOMAnalysis(
        id=uuid.uuid4(),
        board_id=board.id,
        analysis_status=BOMAnalysisStatus.completed,
        total_rows=100,
        valid_rows=100,
        invalid_rows=0,
        identified_components=0,
        unidentified_components=100,
    )
    db_session.add(analysis)
    db_session.flush()
    for i in range(100):
        db_session.add(
            BOMLine(
                id=uuid.uuid4(),
                analysis_id=analysis.id,
                row_number=i + 1,
                original_part_number=f"X-{i}",
                quantity="1",
                quantity_value=1.0,
                identification_status=BOMLineIdentificationStatus.not_found,
                validation_status=BOMLineValidationStatus.valid,
            )
        )
    db_session.commit()
    payload = ReportingService(db_session).preview(report_type="bom_analysis", bom_analysis_id=analysis.id)
    t0 = time.perf_counter()
    data = build_xlsx_bytes(payload)
    elapsed = time.perf_counter() - t0
    _perf("xlsx_export_100_lines", elapsed)
    assert data[:2] == b"PK"
    assert elapsed < 12.0


def test_baseline_assistant_turns(db_session: Session) -> None:
    service = AssistantService(db_session)
    conv = service.create_conversation(title="perf")
    t0 = time.perf_counter()
    for i in range(10):
        service.send_message(conv.id, f"What can you help with? {i}")
    elapsed = time.perf_counter() - t0
    _perf("assistant_10_turns", elapsed)
    assert elapsed < 15.0


def test_baseline_multi_user_token_issue(db_session: Session) -> None:
    """Sequential multi-user auth (SQLite sessions are not thread-safe)."""
    users = []
    for i in range(4):
        user = User(
            id=uuid.uuid4(),
            email=f"perf{i}@recyclai.test",
            password_hash=hash_password("PerfPassw0rd!"),
            role=UserRole.ANALYST.value,
            is_active=True,
        )
        db_session.add(user)
        users.append(user)
    db_session.commit()
    for user in users:
        ensure_user_project(db_session, user)

    t0 = time.perf_counter()
    for user in users:
        AuthService(db_session)._issue_tokens(user)
    elapsed = time.perf_counter() - t0
    _perf("multi_user_auth_issue_4", elapsed)
    assert elapsed < 10.0
