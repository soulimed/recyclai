"""Upload endpoints — Phase 1A / 7B auth."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy.orm import Session

from app.core.access import ensure_analysis_access, ensure_upload_access, user_project_ids
from sqlalchemy import select

from app.core.deps import CurrentUser, require_permission
from app.db.models import Analysis, UploadedFile, User
from app.db.session import get_db
from app.modules.ingestion.errors import IngestionError, NotFoundError, ValidationError
from app.modules.ingestion.service import IngestionService
from app.schemas.upload import ComponentReferenceCreate, UploadedFileRead

router = APIRouter()


def _serialize(row) -> UploadedFileRead:
    return UploadedFileRead.model_validate(row)


@router.post("", response_model=UploadedFileRead, status_code=201)
async def upload_file(
    analysis_id: UUID = Form(...),
    file: UploadFile | None = File(None),
    component_reference: str | None = Form(None),
    user: User = Depends(require_permission("upload.write")),
    db: Session = Depends(get_db),
) -> UploadedFileRead:
    ensure_analysis_access(db, user, analysis_id)
    service = IngestionService(db)
    try:
        if component_reference and component_reference.strip():
            row = service.ingest_component_reference(
                analysis_id=analysis_id,
                reference=component_reference,
            )
            return _serialize(row)

        if file is None:
            raise ValidationError("Provide a file or a component_reference.")

        data = await file.read()
        row = service.ingest_bytes(
            analysis_id=analysis_id,
            filename=file.filename or "upload.bin",
            content_type=file.content_type,
            data=data,
        )
        return _serialize(row)
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc
    except IngestionError as exc:
        raise HTTPException(status_code=422, detail=exc.message) from exc


@router.post("/component-reference", response_model=UploadedFileRead, status_code=201)
def upload_component_reference(
    payload: ComponentReferenceCreate,
    user: User = Depends(require_permission("upload.write")),
    db: Session = Depends(get_db),
) -> UploadedFileRead:
    ensure_analysis_access(db, user, payload.analysis_id)
    service = IngestionService(db)
    try:
        row = service.ingest_component_reference(
            analysis_id=payload.analysis_id,
            reference=payload.reference,
        )
        return _serialize(row)
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc
    except IngestionError as exc:
        raise HTTPException(status_code=422, detail=exc.message) from exc


@router.get("", response_model=list[UploadedFileRead])
def list_uploads(
    user: CurrentUser,
    analysis_id: UUID | None = None,
    db: Session = Depends(get_db),
) -> list[UploadedFileRead]:
    if analysis_id is not None:
        ensure_analysis_access(db, user, analysis_id)
        service = IngestionService(db)
        rows = service.list_uploads(analysis_id=analysis_id)
        return [_serialize(row) for row in rows]

    # Scope to accessible projects
    project_ids = user_project_ids(db, user)
    if not project_ids:
        return []
    analysis_ids = list(
        db.scalars(select(Analysis.id).where(Analysis.project_id.in_(project_ids))).all()
    )
    if not analysis_ids:
        return []
    rows = list(
        db.scalars(select(UploadedFile).where(UploadedFile.analysis_id.in_(analysis_ids))).all()
    )
    return [_serialize(row) for row in rows]


@router.get("/{file_id}", response_model=UploadedFileRead)
def get_upload(file_id: UUID, user: CurrentUser, db: Session = Depends(get_db)) -> UploadedFileRead:
    ensure_upload_access(db, user, file_id)
    service = IngestionService(db)
    try:
        row = service.get_upload(file_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc
    return _serialize(row)


@router.delete("/{file_id}", status_code=204, response_class=Response)
def delete_upload(
    file_id: UUID,
    user: User = Depends(require_permission("upload.write")),
    db: Session = Depends(get_db),
) -> Response:
    ensure_upload_access(db, user, file_id)
    service = IngestionService(db)
    try:
        service.delete_upload(file_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=exc.message) from exc
    return Response(status_code=204)
