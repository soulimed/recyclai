"""Analysis endpoints — Phase 1A / 7B auth."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.access import ensure_analysis_access
from app.core.deps import CurrentUser, require_permission
from app.db.models import User
from app.db.session import get_db
from app.modules.ingestion.bootstrap import ensure_user_project
from app.modules.ingestion.errors import NotFoundError
from app.modules.ingestion.service import IngestionService
from app.schemas.upload import AnalysisCreate, AnalysisRead, UploadedFileRead

router = APIRouter()


def _to_analysis_read(analysis, file_count: int = 0) -> AnalysisRead:
    return AnalysisRead(
        id=analysis.id,
        project_id=analysis.project_id,
        title=analysis.title,
        status=analysis.status.value if hasattr(analysis.status, "value") else str(analysis.status),
        input_type=analysis.input_type,
        notes=analysis.notes,
        created_at=analysis.created_at,
        updated_at=analysis.updated_at,
        file_count=file_count,
    )


@router.post("", response_model=AnalysisRead, status_code=201)
def create_analysis(
    payload: AnalysisCreate,
    user: User = Depends(require_permission("analysis.write")),
    db: Session = Depends(get_db),
) -> AnalysisRead:
    project = ensure_user_project(db, user)
    service = IngestionService(db)
    analysis = service.create_analysis(
        title=payload.title,
        input_type=payload.input_type,
        notes=payload.notes,
        project_id=project.id,
    )
    return _to_analysis_read(analysis, file_count=0)


@router.get("/{analysis_id}", response_model=AnalysisRead)
def get_analysis(
    analysis_id: UUID,
    user: CurrentUser,
    db: Session = Depends(get_db),
) -> AnalysisRead:
    ensure_analysis_access(db, user, analysis_id)
    service = IngestionService(db)
    try:
        analysis = service.get_analysis(analysis_id)
        files = service.list_analysis_files(analysis_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc
    return _to_analysis_read(analysis, file_count=len(files))


@router.get("/{analysis_id}/files", response_model=list[UploadedFileRead])
def list_analysis_files(
    analysis_id: UUID,
    user: CurrentUser,
    db: Session = Depends(get_db),
) -> list[UploadedFileRead]:
    ensure_analysis_access(db, user, analysis_id)
    service = IngestionService(db)
    try:
        files = service.list_analysis_files(analysis_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc
    return [UploadedFileRead.model_validate(f) for f in files]
