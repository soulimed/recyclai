"""PCB vision API — Phase 4A."""

from __future__ import annotations

import tempfile
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser
from app.db.session import get_db
from app.modules.vision.integration import VisionIntegrationService
from app.modules.vision.matching import VisionMatchingService
from app.modules.vision.service import VisionAnalysisService
from app.schemas.vision import (
    AnalyzeVisionRequest,
    DetectionRead,
    OCRResultRead,
    VisionAnalysisDetail,
    VisionAnalysisSummary,
    VisionListResponse,
)
from app.schemas.vision_integration import (
    ReviewDetectionRequest,
    TransferRequest,
    VisionMatchRead,
    VisionReviewRead,
    VisualBOMRead,
)

router = APIRouter()


def _summary(row) -> VisionAnalysisSummary:
    return VisionAnalysisSummary(
        id=row.id,
        analysis_id=row.analysis_id,
        source_file_id=row.source_file_id,
        processing_status=row.processing_status.value,
        model_version=row.model_version,
        dataset_version=row.dataset_version,
        mode=row.mode,
        message=row.message,
        inference_ms=row.inference_ms,
        completed_at=row.completed_at,
        created_at=row.created_at,
        detection_count=len(getattr(row, "detections", None) or []),
    )


def _detail(row) -> VisionAnalysisDetail:
    base = _summary(row)
    return VisionAnalysisDetail(
        **base.model_dump(),
        processed_image_path=row.processed_image_path,
        overlay_image_path=row.overlay_image_path,
        image_meta=row.image_meta,
        detections=[DetectionRead.model_validate(d) for d in row.detections],
    )


@router.post("/analyze", response_model=VisionAnalysisDetail)
async def analyze_vision_upload(
    file: UploadFile = File(...),
    analysis_id: UUID | None = Form(None),
    db: Session = Depends(get_db),
) -> VisionAnalysisDetail:
    service = VisionAnalysisService(db)
    suffix = Path(file.filename or "image.png").suffix.lower() or ".png"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail="Empty image upload")
        tmp.write(content)
        tmp_path = Path(tmp.name)
    try:
        row = service.analyze_image_path(
            tmp_path,
            original_filename=file.filename or "pcb.png",
            analysis_id=analysis_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        tmp_path.unlink(missing_ok=True)
    return _detail(row)


@router.post("/analyze/from-upload", response_model=VisionAnalysisDetail)
def analyze_vision_from_upload(
    payload: AnalyzeVisionRequest,
    db: Session = Depends(get_db),
) -> VisionAnalysisDetail:
    if payload.source_file_id is None:
        raise HTTPException(status_code=400, detail="source_file_id is required")
    service = VisionAnalysisService(db)
    try:
        row = service.analyze_uploaded_file(
            payload.source_file_id,
            analysis_id=payload.analysis_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _detail(row)


@router.get("/analyses", response_model=VisionListResponse)
def list_vision_analyses(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> VisionListResponse:
    service = VisionAnalysisService(db)
    items, total = service.list_analyses(limit=limit, offset=offset)
    detailed = []
    for item in items:
        full = service.get_analysis(item.id)
        detailed.append(_summary(full) if full else _summary(item))
    return VisionListResponse(items=detailed, total=total, limit=limit, offset=offset)


@router.get("/analyses/{analysis_id}", response_model=VisionAnalysisDetail)
def get_vision_analysis(analysis_id: UUID, db: Session = Depends(get_db)) -> VisionAnalysisDetail:
    service = VisionAnalysisService(db)
    row = service.get_analysis(analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Vision analysis not found")
    return _detail(row)


@router.get("/analyses/{analysis_id}/detections", response_model=list[DetectionRead])
def get_detections(analysis_id: UUID, db: Session = Depends(get_db)) -> list[DetectionRead]:
    service = VisionAnalysisService(db)
    row = service.get_analysis(analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Vision analysis not found")
    return [DetectionRead.model_validate(d) for d in row.detections]


@router.get("/analyses/{analysis_id}/ocr", response_model=list[OCRResultRead])
def get_ocr(analysis_id: UUID, db: Session = Depends(get_db)) -> list[OCRResultRead]:
    service = VisionAnalysisService(db)
    row = service.get_analysis(analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Vision analysis not found")
    out: list[OCRResultRead] = []
    for det in row.detections:
        out.extend(OCRResultRead.model_validate(o) for o in det.ocr_results)
    return out


@router.get("/models")
def get_models(db: Session = Depends(get_db)) -> dict:
    return VisionAnalysisService(db).list_models()


@router.get("/datasets/statistics")
def get_dataset_statistics(db: Session = Depends(get_db)) -> dict:
    return VisionAnalysisService(db).dataset_stats()


@router.post("/datasets/validate")
def validate_dataset_endpoint(db: Session = Depends(get_db)) -> dict:
    return VisionAnalysisService(db).validate_dataset()


# --- Phase 4B: identification + Visual BOM ---


@router.post("/analyses/{analysis_id}/associate")
def associate_analysis_detections(analysis_id: UUID, db: Session = Depends(get_db)) -> dict:
    service = VisionMatchingService(db)
    try:
        return service.associate_analysis(analysis_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/detections/{detection_id}/associate", response_model=DetectionRead)
def associate_detection(detection_id: UUID, db: Session = Depends(get_db)) -> DetectionRead:
    service = VisionMatchingService(db)
    try:
        det = service.associate_detection(detection_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return DetectionRead.model_validate(det)


@router.get("/detections/{detection_id}/candidates", response_model=list[VisionMatchRead])
def get_detection_candidates(detection_id: UUID, db: Session = Depends(get_db)) -> list[VisionMatchRead]:
    service = VisionMatchingService(db)
    det = service.get_detection(detection_id)
    if det is None:
        raise HTTPException(status_code=404, detail="Detection not found")
    return [VisionMatchRead.model_validate(m) for m in det.matches]


@router.post("/detections/{detection_id}/review", response_model=DetectionRead)
def review_detection(
    detection_id: UUID,
    payload: ReviewDetectionRequest,
    user: CurrentUser,
    db: Session = Depends(get_db),
) -> DetectionRead:
    service = VisionIntegrationService(db)
    try:
        det = service.review_detection(
            detection_id,
            action=payload.action,
            component_id=payload.component_id,
            match_id=payload.match_id,
            corrected_ocr=payload.corrected_ocr,
            notes=payload.notes,
            reviewer_id=str(user.id),
            reviewer_email=getattr(user, "email", None),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return DetectionRead.model_validate(det)


@router.get("/detections/{detection_id}/reviews", response_model=list[VisionReviewRead])
def get_detection_reviews(detection_id: UUID, db: Session = Depends(get_db)) -> list[VisionReviewRead]:
    service = VisionMatchingService(db)
    det = service.get_detection(detection_id)
    if det is None:
        raise HTTPException(status_code=404, detail="Detection not found")
    return [VisionReviewRead.model_validate(r) for r in det.reviews]


@router.get("/detections/{detection_id}/traceability")
def get_detection_traceability(detection_id: UUID, db: Session = Depends(get_db)) -> dict:
    service = VisionIntegrationService(db)
    try:
        return service.detection_traceability(detection_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/analyses/{analysis_id}/visual-bom", response_model=VisualBOMRead)
def generate_visual_bom(analysis_id: UUID, db: Session = Depends(get_db)) -> VisualBOMRead:
    service = VisionIntegrationService(db)
    try:
        bom = service.generate_visual_bom(analysis_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return VisualBOMRead.model_validate(bom)


@router.get("/visual-boms")
def list_visual_boms(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> dict:
    service = VisionIntegrationService(db)
    items, total = service.list_visual_boms(limit=limit, offset=offset)
    return {
        "items": [VisualBOMRead.model_validate(i) for i in items],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/visual-boms/{visual_bom_id}", response_model=VisualBOMRead)
def get_visual_bom(visual_bom_id: UUID, db: Session = Depends(get_db)) -> VisualBOMRead:
    service = VisionIntegrationService(db)
    bom = service.get_visual_bom(visual_bom_id)
    if bom is None:
        raise HTTPException(status_code=404, detail="Visual BOM not found")
    return VisualBOMRead.model_validate(bom)


@router.post("/visual-boms/{visual_bom_id}/transfer")
def transfer_visual_bom(
    visual_bom_id: UUID,
    payload: TransferRequest,
    db: Session = Depends(get_db),
) -> dict:
    service = VisionIntegrationService(db)
    try:
        return service.transfer_to_phase3(
            visual_bom_id,
            board_name=payload.board_name,
            only_confirmed=payload.only_confirmed,
            auto_analyze=payload.auto_analyze,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
