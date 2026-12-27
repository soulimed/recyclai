"""Lightweight performance / reliability smoke tests (not load-test certification)."""

from __future__ import annotations

import time
import uuid

from sqlalchemy.orm import Session

from app.db.models import (
    BOMAnalysis,
    BOMAnalysisStatus,
    BOMLine,
    BOMLineIdentificationStatus,
    BOMLineValidationStatus,
)
from app.modules.agent.service import AssistantService
from app.modules.bom.service import BOMAnalysisService
from app.modules.crm_srm.knowledge_interface import MaterialKnowledgeInterface
from app.modules.reporting.excel_export import build_xlsx_bytes
from app.modules.reporting.service import ReportingService


def test_large_bom_import_rows_smoke(db_session: Session) -> None:
    bom = BOMAnalysisService(db_session)
    board = bom.create_board(name="LargePerf")
    analysis = BOMAnalysis(
        id=uuid.uuid4(),
        board_id=board.id,
        analysis_status=BOMAnalysisStatus.completed,
        total_rows=500,
        valid_rows=500,
        invalid_rows=0,
        identified_components=0,
        unidentified_components=500,
    )
    db_session.add(analysis)
    db_session.flush()
    t0 = time.perf_counter()
    for i in range(500):
        db_session.add(
            BOMLine(
                id=uuid.uuid4(),
                analysis_id=analysis.id,
                row_number=i + 1,
                original_part_number=f"PERF-{i}",
                quantity="1",
                quantity_value=1.0,
                identification_status=BOMLineIdentificationStatus.not_found,
                validation_status=BOMLineValidationStatus.valid,
            )
        )
    db_session.commit()
    elapsed = time.perf_counter() - t0
    # Soft budget — flag if pathological
    assert elapsed < 15.0, f"Inserting 500 BOM lines took {elapsed:.2f}s"


def test_large_xlsx_export_smoke(db_session: Session) -> None:
    bom = BOMAnalysisService(db_session)
    board = bom.create_board(name="XlsxPerf")
    analysis = BOMAnalysis(
        id=uuid.uuid4(),
        board_id=board.id,
        analysis_status=BOMAnalysisStatus.completed,
        total_rows=200,
        valid_rows=200,
        invalid_rows=0,
        identified_components=0,
        unidentified_components=200,
    )
    db_session.add(analysis)
    db_session.flush()
    for i in range(200):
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
    reporting = ReportingService(db_session)
    payload = reporting.preview(report_type="bom_analysis", bom_analysis_id=analysis.id)
    t0 = time.perf_counter()
    data = build_xlsx_bytes(payload)
    elapsed = time.perf_counter() - t0
    assert data[:2] == b"PK"
    assert elapsed < 10.0, f"XLSX export took {elapsed:.2f}s"


def test_repeated_material_search_smoke(db_session: Session) -> None:
    from app.modules.crm_srm.import_materials import import_materials
    from pathlib import Path

    dataset = Path(__file__).resolve().parents[3] / "data" / "reference" / "materials_eu_2024_1252.json"
    import_materials(db_session, dataset_path=dataset)
    kb = MaterialKnowledgeInterface(db_session)
    t0 = time.perf_counter()
    for _ in range(50):
        kb.lookup("gold")
        kb.lookup("copper")
    elapsed = time.perf_counter() - t0
    assert elapsed < 5.0, f"100 KB lookups took {elapsed:.2f}s"


def test_conversation_history_growth_smoke(db_session: Session) -> None:
    service = AssistantService(db_session)
    conv = service.create_conversation(title="hist")
    t0 = time.perf_counter()
    for i in range(20):
        service.send_message(conv.id, f"What can you help with? ping {i}")
    elapsed = time.perf_counter() - t0
    full = service.get_conversation(conv.id)
    assert full is not None
    assert len(full.messages) >= 40
    assert elapsed < 20.0, f"20 assistant turns took {elapsed:.2f}s"
