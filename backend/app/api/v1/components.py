"""Component intelligence API — Phase 2."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.deps import require_roles
from app.core.roles import UserRole
from app.db.models import ElectronicComponent, User
from app.db.session import get_db
from app.modules.crm_srm.knowledge_interface import MaterialKnowledgeInterface
from app.modules.identification.service import ComponentIdentificationService, IdentifyRequest
from app.schemas.components import (
    BatchIdentifyRequest,
    ComponentDetail,
    ComponentEvidenceRead,
    ComponentListResponse,
    ComponentMaterialRead,
    ComponentReviewRead,
    ComponentSummary,
    DeclarationIngestRequest,
    IdentifyRequestBody,
    IdentifyResponse,
    ReviewRequest,
)

router = APIRouter()


def _summary(component: ElectronicComponent) -> ComponentSummary:
    return ComponentSummary.model_validate(component)


def _enrich_materials(db: Session, component: ElectronicComponent) -> list[ComponentMaterialRead]:
    kb = MaterialKnowledgeInterface(db)
    items: list[ComponentMaterialRead] = []
    for row in component.materials:
        crm = srm = precious = None
        if row.material_id:
            cls = kb.get_regulatory_classification(row.material_id)
            crm, srm, precious = cls["crm"], cls["srm"], cls["precious"]
        items.append(
            ComponentMaterialRead(
                id=row.id,
                original_material_name=row.original_material_name,
                material_id=row.material_id,
                mass_fraction=row.mass_fraction,
                mass_value=row.mass_value,
                unit=row.unit,
                evidence_type=row.evidence_type.value,
                confidence=row.confidence.value,
                estimation_status=row.estimation_status.value,
                verification_status=row.verification_status.value,
                unresolved=row.unresolved,
                mapping_notes=row.mapping_notes,
                crm=crm,
                srm=srm,
                precious=precious,
            )
        )
    return items


def _detail(db: Session, component: ElectronicComponent) -> ComponentDetail:
    base = _summary(component)
    return ComponentDetail(
        **base.model_dump(),
        description=component.description,
        component_family=component.component_family,
        markings=component.markings,
        technical_specifications=component.technical_specifications,
        created_at=component.created_at,
        updated_at=component.updated_at,
        datasheets=component.datasheets,
        materials=_enrich_materials(db, component),
        evidence=component.evidence,
        reviews=component.reviews,
    )


@router.post("/identify", response_model=IdentifyResponse)
def identify_component(payload: IdentifyRequestBody, db: Session = Depends(get_db)) -> IdentifyResponse:
    service = ComponentIdentificationService(db)
    result = service.identify_component(
        IdentifyRequest(
            manufacturer=payload.manufacturer,
            part_number=payload.part_number,
            markings=payload.markings,
            component_category=payload.component_category,
            register_if_missing=payload.register_if_missing,
            attach_synthetic_materials=payload.attach_synthetic_materials,
        )
    )
    component_detail = None
    if result.component:
        full = service.get_component(result.component.id)
        component_detail = _detail(db, full) if full else None
    return IdentifyResponse(
        status=result.status,
        message=result.message,
        component=component_detail,
        candidates=[_summary(c) for c in result.candidates],
        provider_notes=result.provider_notes,
    )


@router.post("/identify/batch")
def batch_identify(payload: BatchIdentifyRequest, db: Session = Depends(get_db)) -> dict:
    service = ComponentIdentificationService(db)
    requests = [
        IdentifyRequest(
            manufacturer=item.manufacturer,
            part_number=item.part_number,
            markings=item.markings,
            component_category=item.component_category,
        )
        for item in payload.items
    ]
    return service.batch_identify(requests)


@router.get("", response_model=ComponentListResponse)
def list_components(
    q: str | None = None,
    manufacturer: str | None = None,
    part_number: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> ComponentListResponse:
    service = ComponentIdentificationService(db)
    items, total = service.search_component(
        q=q, manufacturer=manufacturer, part_number=part_number, limit=limit, offset=offset
    )
    return ComponentListResponse(
        items=[_summary(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/search", response_model=ComponentListResponse)
def search_components(
    q: str = Query(..., min_length=1),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> ComponentListResponse:
    return list_components(q=q, limit=limit, offset=offset, db=db)


@router.get("/{component_id}", response_model=ComponentDetail)
def get_component(component_id: UUID, db: Session = Depends(get_db)) -> ComponentDetail:
    service = ComponentIdentificationService(db)
    component = service.get_component(component_id)
    if component is None:
        raise HTTPException(status_code=404, detail="Component not found")
    return _detail(db, component)


@router.get("/{component_id}/datasheets")
def get_datasheets(component_id: UUID, db: Session = Depends(get_db)):
    service = ComponentIdentificationService(db)
    component = service.get_component(component_id)
    if component is None:
        raise HTTPException(status_code=404, detail="Component not found")
    return component.datasheets


@router.post("/{component_id}/datasheets/extract-text")
def extract_datasheet_text(
    component_id: UUID,
    payload: dict,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.REVIEWER)),
):
    """Extract candidate datasheet fields from provided text.

    Body: { "text": "...", "filename": optional, "persist_to_datasheet_id": optional UUID }
    Does not invent mass from dimensions. Results are extracted_unverified until review.
    VIEWER role is denied (write-like extraction / persist).
    """
    from app.db.models import ComponentDatasheet
    from app.modules.documents.datasheet_extraction import extract_datasheet_fields

    service = ComponentIdentificationService(db)
    component = service.get_component(component_id)
    if component is None:
        raise HTTPException(status_code=404, detail="Component not found")
    text = str(payload.get("text") or "")
    if not text.strip():
        raise HTTPException(status_code=400, detail="text is required")
    report = extract_datasheet_fields(text, filename=payload.get("filename"))
    ds_id = payload.get("persist_to_datasheet_id")
    if ds_id:
        ds = db.get(ComponentDatasheet, UUID(str(ds_id)))
        if ds is None or ds.component_id != component_id:
            raise HTTPException(status_code=404, detail="Datasheet not found for component")
        ds.extracted_metadata = report
        ds.extraction_status = "text_fields_extracted"
        db.commit()
    return report


@router.get("/{component_id}/evidence-quality")
def get_evidence_quality(
    component_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.REVIEWER, UserRole.VIEWER)),
):
    from app.modules.composition.evidence_quality import evidence_quality_report

    try:
        return evidence_quality_report(db, component_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{component_id}/manufacturer-coverage")
def get_manufacturer_coverage(
    component_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.REVIEWER, UserRole.VIEWER)),
):
    from app.modules.composition.manufacturer_coverage import coverage_for_component

    try:
        return coverage_for_component(db, component_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{component_id}/materials", response_model=list[ComponentMaterialRead])
def get_materials(component_id: UUID, db: Session = Depends(get_db)) -> list[ComponentMaterialRead]:
    service = ComponentIdentificationService(db)
    component = service.get_component(component_id)
    if component is None:
        raise HTTPException(status_code=404, detail="Component not found")
    return _enrich_materials(db, component)


@router.get("/{component_id}/evidence", response_model=list[ComponentEvidenceRead])
def get_evidence(component_id: UUID, db: Session = Depends(get_db)) -> list[ComponentEvidenceRead]:
    service = ComponentIdentificationService(db)
    component = service.get_component(component_id)
    if component is None:
        raise HTTPException(status_code=404, detail="Component not found")
    return component.evidence


@router.get("/{component_id}/history", response_model=list[ComponentReviewRead])
def get_history(component_id: UUID, db: Session = Depends(get_db)) -> list[ComponentReviewRead]:
    service = ComponentIdentificationService(db)
    component = service.get_component(component_id)
    if component is None:
        raise HTTPException(status_code=404, detail="Component not found")
    return component.reviews


@router.post("/{component_id}/review", response_model=ComponentReviewRead)
def review_component(
    component_id: UUID,
    payload: ReviewRequest,
    db: Session = Depends(get_db),
) -> ComponentReviewRead:
    service = ComponentIdentificationService(db)
    try:
        review = service.request_manual_verification(
            component_id,
            action=payload.action,
            reviewer_notes=payload.reviewer_notes,
            selected_candidate_id=payload.selected_candidate_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return review


@router.post("/{component_id}/declarations")
def ingest_declaration(
    component_id: UUID,
    payload: DeclarationIngestRequest,
    db: Session = Depends(get_db),
):
    service = ComponentIdentificationService(db)
    try:
        declaration = service.attach_declaration(
            component_id,
            payload.materials,
            declaration_type=payload.declaration_type,
            document_reference=payload.document_reference,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"declaration_id": str(declaration.id), "material_rows": len(payload.materials)}
