"""Professional reporting API — Phase 6A / 7B auth."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.access import accessible_report_filter, ensure_report_access
from app.core.deps import CurrentUser, require_permission
from app.db.models import User
from app.db.session import get_db
from app.modules.reporting.service import ReportingService
from app.schemas.reports import (
    GeneratedReportDetail,
    GeneratedReportListResponse,
    GeneratedReportSummary,
    ReportGenerateRequest,
    ReportPreviewRequest,
)

router = APIRouter()


@router.post("/preview")
def preview_report(
    body: ReportPreviewRequest,
    user: User = Depends(require_permission("report.read")),
    db: Session = Depends(get_db),
) -> dict:
    service = ReportingService(db)
    try:
        return service.preview(**body.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/generate", response_model=GeneratedReportDetail)
def generate_report(
    body: ReportGenerateRequest,
    user: User = Depends(require_permission("report.write")),
    db: Session = Depends(get_db),
) -> GeneratedReportDetail:
    service = ReportingService(db)
    try:
        row = service.generate(**body.model_dump(), created_by_user_id=user.id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return GeneratedReportDetail.model_validate(row)


@router.get("", response_model=GeneratedReportListResponse)
def list_reports(
    user: CurrentUser,
    report_type: str | None = None,
    bom_analysis_id: UUID | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> GeneratedReportListResponse:
    service = ReportingService(db)
    access = accessible_report_filter(db, user)
    items, total = service.list_reports(
        report_type=report_type,
        bom_analysis_id=bom_analysis_id,
        access_filter=access,
        limit=limit,
        offset=offset,
    )
    return GeneratedReportListResponse(
        items=[GeneratedReportSummary.model_validate(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{report_id}", response_model=GeneratedReportDetail)
def get_report(
    report_id: UUID,
    user: CurrentUser,
    db: Session = Depends(get_db),
) -> GeneratedReportDetail:
    ensure_report_access(db, user, report_id)
    service = ReportingService(db)
    row = service.get_report(report_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return GeneratedReportDetail.model_validate(row)


@router.get("/{report_id}/download")
def download_report(
    report_id: UUID,
    user: CurrentUser,
    db: Session = Depends(get_db),
) -> Response:
    ensure_report_access(db, user, report_id)
    service = ReportingService(db)
    row = service.get_report(report_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Report not found")
    try:
        data, content_type, filename = service.resolve_file(row)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content=data,
        media_type=content_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
