"""BOM analysis API — Phase 3."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.bom.service import BOMAnalysisService
from app.schemas.bom import (
    BOMAnalysisDetail,
    BOMAnalysisSummary,
    BOMLineRead,
    BOMListResponse,
    ResolveLineRequest,
)

router = APIRouter()


def _summary(analysis) -> BOMAnalysisSummary:
    return BOMAnalysisSummary.model_validate(analysis)


def _detail(analysis) -> BOMAnalysisDetail:
    return BOMAnalysisDetail(
        **_summary(analysis).model_dump(),
        column_mapping=analysis.column_mapping,
        validation_report=analysis.validation_report,
        summary_snapshot=analysis.summary_snapshot,
        materials_snapshot=analysis.materials_snapshot,
        report_payload=analysis.report_payload,
        lines=[BOMLineRead.model_validate(line) for line in analysis.lines],
    )


@router.post("/import", response_model=BOMAnalysisDetail)
async def import_bom(
    file: UploadFile = File(...),
    board_name: str | None = Form(None),
    board_id: UUID | None = Form(None),
    project_id: UUID | None = Form(None),
    column_mapping: str | None = Form(None),
    auto_analyze: bool = Form(False),
    db: Session = Depends(get_db),
) -> BOMAnalysisDetail:
    filename = file.filename or "bom.csv"
    suffix = Path(filename).suffix.lower()
    if suffix not in {".xlsx", ".csv"}:
        raise HTTPException(status_code=400, detail="Only .xlsx and .csv BOM files are supported.")

    mapping = None
    if column_mapping:
        try:
            raw = json.loads(column_mapping)
            mapping = {k: (v if v else None) for k, v in raw.items()}
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=400, detail="column_mapping must be JSON") from exc

    service = BOMAnalysisService(db)
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")
        tmp.write(content)
        tmp_path = Path(tmp.name)
    try:
        analysis = service.import_bom_file(
            path=tmp_path,
            original_filename=filename,
            board_name=board_name,
            board_id=board_id,
            project_id=project_id,
            column_mapping=mapping,
            auto_analyze=auto_analyze,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        tmp_path.unlink(missing_ok=True)

    full = service.get_analysis(analysis.id)
    if full is None:
        raise HTTPException(status_code=500, detail="Import succeeded but analysis missing")
    return _detail(full)


@router.post("/{analysis_id}/analyze", response_model=BOMAnalysisDetail)
def analyze_bom(analysis_id: UUID, db: Session = Depends(get_db)) -> BOMAnalysisDetail:
    service = BOMAnalysisService(db)
    try:
        analysis = service.analyze(analysis_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _detail(analysis)


@router.get("", response_model=BOMListResponse)
def list_bom_analyses(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> BOMListResponse:
    service = BOMAnalysisService(db)
    items, total = service.list_analyses(limit=limit, offset=offset)
    return BOMListResponse(
        items=[_summary(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{analysis_id}", response_model=BOMAnalysisDetail)
def get_bom_analysis(analysis_id: UUID, db: Session = Depends(get_db)) -> BOMAnalysisDetail:
    service = BOMAnalysisService(db)
    analysis = service.get_analysis(analysis_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail="BOM analysis not found")
    return _detail(analysis)


@router.get("/{analysis_id}/lines", response_model=list[BOMLineRead])
def get_bom_lines(
    analysis_id: UUID,
    status: str | None = None,
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> list[BOMLineRead]:
    service = BOMAnalysisService(db)
    analysis = service.get_analysis(analysis_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail="BOM analysis not found")
    lines = list(analysis.lines)
    if status:
        lines = [
            l
            for l in lines
            if l.identification_status.value == status or l.validation_status.value == status
        ]
    return [BOMLineRead.model_validate(l) for l in lines[offset : offset + limit]]


@router.get("/{analysis_id}/materials")
def get_bom_materials(analysis_id: UUID, db: Session = Depends(get_db)) -> dict:
    service = BOMAnalysisService(db)
    analysis = service.get_analysis(analysis_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail="BOM analysis not found")
    return analysis.materials_snapshot or {"materials": [], "message": "Run analyze first"}


@router.get("/{analysis_id}/summary")
def get_bom_summary(analysis_id: UUID, db: Session = Depends(get_db)) -> dict:
    service = BOMAnalysisService(db)
    analysis = service.get_analysis(analysis_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail="BOM analysis not found")
    return analysis.summary_snapshot or {"message": "Run analyze first"}


@router.get("/{analysis_id}/validation")
def get_bom_validation(analysis_id: UUID, db: Session = Depends(get_db)) -> dict:
    service = BOMAnalysisService(db)
    analysis = service.get_analysis(analysis_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail="BOM analysis not found")
    return analysis.validation_report or {}


@router.post("/{analysis_id}/resolve", response_model=BOMLineRead)
def resolve_bom_line(
    analysis_id: UUID,
    payload: ResolveLineRequest,
    db: Session = Depends(get_db),
) -> BOMLineRead:
    service = BOMAnalysisService(db)
    try:
        line = service.resolve_line(
            analysis_id,
            line_id=payload.line_id,
            component_id=payload.component_id,
            action=payload.action,
            notes=payload.notes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return BOMLineRead.model_validate(line)
