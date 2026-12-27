"""Material knowledge base API — Phase 1B."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.deps import require_permission
from app.db.models import ClassificationType, Material, User
from app.db.session import get_db
from app.modules.crm_srm.import_materials import import_materials
from app.modules.crm_srm.material_classification_service import MaterialClassificationService
from app.schemas.materials import (
    ImportReportRead,
    MaterialClassificationRead,
    MaterialDetail,
    MaterialListResponse,
    MaterialSearchHit,
    MaterialSearchResponse,
    MaterialSourceRead,
    MaterialStatistics,
    MaterialSummary,
    RegulatoryVersionRead,
)

router = APIRouter()


def _summary(material: Material, service: MaterialClassificationService) -> MaterialSummary:
    statuses = sorted({c.verification_status.value for c in material.classifications})
    return MaterialSummary(
        id=material.id,
        canonical_key=material.canonical_key,
        standardized_name=material.standardized_name,
        chemical_symbol=material.chemical_symbol,
        chemical_formula=material.chemical_formula,
        atomic_number=material.atomic_number,
        is_crm=service.is_crm(material.id),
        is_srm=service.is_srm(material.id),
        is_precious=service.is_precious(material.id),
        verification_statuses=statuses,
    )


def _detail(material: Material, service: MaterialClassificationService) -> MaterialDetail:
    base = _summary(material, service)
    sources = service.get_sources_for_material(material.id)
    return MaterialDetail(
        **base.model_dump(),
        description=material.description,
        manually_verified=material.manually_verified,
        created_at=material.created_at,
        updated_at=material.updated_at,
        aliases=material.aliases,
        classifications=material.classifications,
        sources=sources,
    )


@router.get("", response_model=MaterialListResponse)
def list_materials(
    q: str | None = Query(None),
    classification: str | None = Query(None, description="CRM|SRM|PRECIOUS"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> MaterialListResponse:
    service = MaterialClassificationService(db)
    ctype = ClassificationType(classification.upper()) if classification else None
    items, total = service.list_materials(
        limit=limit,
        offset=offset,
        classification=ctype,
        q=q,
    )
    return MaterialListResponse(
        items=[_summary(item, service) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/search", response_model=MaterialSearchResponse)
def search_materials(
    q: str = Query(..., min_length=1),
    limit: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> MaterialSearchResponse:
    service = MaterialClassificationService(db)
    by_symbol = service.get_material_by_symbol(q)
    if by_symbol:
        matches = [
            MaterialSearchHit(material=_summary(m, service), score=1.0, match_reason="symbol")
            for m in by_symbol[:limit]
        ]
    else:
        raw = service.get_material_by_name(q)[:limit]
        matches = [
            MaterialSearchHit(
                material=_summary(m.material, service),
                score=m.score,
                match_reason=m.match_reason,
            )
            for m in raw
        ]
    return MaterialSearchResponse(
        query=q,
        matches=matches,
        ambiguous=len(matches) > 1,
    )


@router.get("/statistics", response_model=MaterialStatistics)
def material_statistics(db: Session = Depends(get_db)) -> MaterialStatistics:
    service = MaterialClassificationService(db)
    return MaterialStatistics(**service.statistics())


@router.post("/import", response_model=ImportReportRead)
def trigger_import(
    user: User = Depends(require_permission("materials.import")),
    db: Session = Depends(get_db),
) -> ImportReportRead:
    report = import_materials(db)
    return ImportReportRead(**report.as_dict())


@router.get("/{material_id}", response_model=MaterialDetail)
def get_material(material_id: UUID, db: Session = Depends(get_db)) -> MaterialDetail:
    service = MaterialClassificationService(db)
    material = service.get_material_by_id(material_id)
    if material is None:
        raise HTTPException(status_code=404, detail="Material not found")
    return _detail(material, service)


@router.get("/{material_id}/classifications", response_model=list[MaterialClassificationRead])
def get_classifications(material_id: UUID, db: Session = Depends(get_db)) -> list[MaterialClassificationRead]:
    service = MaterialClassificationService(db)
    if service.get_material_by_id(material_id) is None:
        raise HTTPException(status_code=404, detail="Material not found")
    return service.get_classification_history(material_id)


@router.get("/{material_id}/sources", response_model=list[MaterialSourceRead])
def get_sources(material_id: UUID, db: Session = Depends(get_db)) -> list[MaterialSourceRead]:
    service = MaterialClassificationService(db)
    if service.get_material_by_id(material_id) is None:
        raise HTTPException(status_code=404, detail="Material not found")
    return service.get_sources_for_material(material_id)


classifications_router = APIRouter()


@classifications_router.get("/crm", response_model=MaterialListResponse)
def list_crm(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> MaterialListResponse:
    service = MaterialClassificationService(db)
    items, total = service.get_materials_by_classification(
        ClassificationType.CRM, limit=limit, offset=offset
    )
    return MaterialListResponse(
        items=[_summary(item, service) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@classifications_router.get("/srm", response_model=MaterialListResponse)
def list_srm(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> MaterialListResponse:
    service = MaterialClassificationService(db)
    items, total = service.get_materials_by_classification(
        ClassificationType.SRM, limit=limit, offset=offset
    )
    return MaterialListResponse(
        items=[_summary(item, service) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@classifications_router.get("/precious", response_model=MaterialListResponse)
def list_precious(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> MaterialListResponse:
    service = MaterialClassificationService(db)
    items, total = service.get_materials_by_classification(
        ClassificationType.PRECIOUS, limit=limit, offset=offset
    )
    return MaterialListResponse(
        items=[_summary(item, service) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


regulatory_router = APIRouter()


@regulatory_router.get("", response_model=list[RegulatoryVersionRead])
def list_regulatory_versions(db: Session = Depends(get_db)) -> list[RegulatoryVersionRead]:
    service = MaterialClassificationService(db)
    return service.get_regulatory_versions()
