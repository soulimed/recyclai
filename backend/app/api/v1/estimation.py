"""Material estimation API — Phase 5."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.mass_estimation.service import MaterialEstimationService
from app.schemas.estimation import (
    CompareRunsRequest,
    ComponentEvidenceBundle,
    ComponentMassCreate,
    ComponentMassRead,
    CompositionEvidenceCreate,
    CompositionEvidenceRead,
    EstimationResultRead,
    EstimationRunDetail,
    EstimationRunListResponse,
    EstimationRunRequest,
    EstimationRunSummary,
    InventorySummaryResponse,
)

router = APIRouter()


def _run_detail(run) -> EstimationRunDetail:
    return EstimationRunDetail(
        **EstimationRunSummary.model_validate(run).model_dump(),
        validation_report=run.validation_report,
        report_payload=run.report_payload,
        results=[EstimationResultRead.model_validate(r) for r in (run.results or [])],
    )


@router.post("/components/{component_id}/mass", response_model=ComponentMassRead)
def create_component_mass(
    component_id: UUID,
    body: ComponentMassCreate,
    db: Session = Depends(get_db),
) -> ComponentMassRead:
    service = MaterialEstimationService(db)
    try:
        row = service.add_component_mass(component_id, **body.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ComponentMassRead.model_validate(row)


@router.get("/components/{component_id}/mass", response_model=list[ComponentMassRead])
def list_component_mass(component_id: UUID, db: Session = Depends(get_db)) -> list[ComponentMassRead]:
    service = MaterialEstimationService(db)
    return [ComponentMassRead.model_validate(r) for r in service.list_component_mass(component_id)]


@router.post("/components/{component_id}/composition", response_model=CompositionEvidenceRead)
def create_composition(
    component_id: UUID,
    body: CompositionEvidenceCreate,
    db: Session = Depends(get_db),
) -> CompositionEvidenceRead:
    service = MaterialEstimationService(db)
    try:
        row = service.add_composition_evidence(component_id, **body.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return CompositionEvidenceRead.model_validate(row)


@router.get("/components/{component_id}/composition", response_model=list[CompositionEvidenceRead])
def list_composition(
    component_id: UUID, db: Session = Depends(get_db)
) -> list[CompositionEvidenceRead]:
    service = MaterialEstimationService(db)
    return [CompositionEvidenceRead.model_validate(r) for r in service.list_composition(component_id)]


@router.get("/components/{component_id}/evidence", response_model=ComponentEvidenceBundle)
def component_evidence(component_id: UUID, db: Session = Depends(get_db)) -> ComponentEvidenceBundle:
    service = MaterialEstimationService(db)
    return ComponentEvidenceBundle(**service.component_evidence_bundle(component_id))


@router.post("/runs", response_model=EstimationRunDetail)
def run_estimation(body: EstimationRunRequest, db: Session = Depends(get_db)) -> EstimationRunDetail:
    service = MaterialEstimationService(db)
    try:
        run = service.run_estimation(
            bom_analysis_id=body.bom_analysis_id,
            visual_bom_id=body.visual_bom_id,
            import_phase2_composition=body.import_phase2_composition,
        )
    except ValueError as exc:
        status = 404 if "not found" in str(exc).lower() else 400
        raise HTTPException(status_code=status, detail=str(exc)) from exc
    return _run_detail(run)


@router.get("/runs", response_model=EstimationRunListResponse)
def list_runs(
    bom_analysis_id: UUID | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> EstimationRunListResponse:
    service = MaterialEstimationService(db)
    items, total = service.list_runs(bom_analysis_id=bom_analysis_id, limit=limit, offset=offset)
    return EstimationRunListResponse(
        items=[EstimationRunSummary.model_validate(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/runs/{run_id}", response_model=EstimationRunDetail)
def get_run(run_id: UUID, db: Session = Depends(get_db)) -> EstimationRunDetail:
    service = MaterialEstimationService(db)
    run = service.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Estimation run not found")
    return _run_detail(run)


@router.get("/runs/{run_id}/inventory", response_model=InventorySummaryResponse)
def inventory_summary(run_id: UUID, db: Session = Depends(get_db)) -> InventorySummaryResponse:
    service = MaterialEstimationService(db)
    run = service.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Estimation run not found")
    results = [EstimationResultRead.model_validate(r) for r in (run.results or [])]
    return InventorySummaryResponse(
        run_id=run.id,
        coverage=run.coverage,
        summary=run.summary,
        crm=[r for r in results if r.crm],
        srm=[r for r in results if r.srm],
        precious=[r for r in results if r.precious],
        unknown_or_incomplete=[
            r
            for r in results
            if r.unknown or r.result_status in {"UNKNOWN", "PARTIALLY_KNOWN", "REQUIRES_REVIEW"}
        ],
        all_materials=results,
    )


@router.get("/runs/{run_id}/provenance/{result_id}")
def result_provenance(run_id: UUID, result_id: UUID, db: Session = Depends(get_db)) -> dict:
    service = MaterialEstimationService(db)
    run = service.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Estimation run not found")
    for row in run.results or []:
        if row.id == result_id:
            return {
                "run_id": str(run_id),
                "result_id": str(result_id),
                "material_name": row.material_name,
                "result_status": row.result_status,
                "provenance": row.provenance,
                "methodology_version": run.methodology_version,
            }
    raise HTTPException(status_code=404, detail="Result not found")


@router.post("/runs/compare")
def compare_runs(body: CompareRunsRequest, db: Session = Depends(get_db)) -> dict:
    service = MaterialEstimationService(db)
    try:
        return service.compare_runs(body.run_a, body.run_b)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/runs/{run_id}/report")
def material_inventory_report(run_id: UUID, db: Session = Depends(get_db)) -> dict:
    service = MaterialEstimationService(db)
    run = service.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Estimation run not found")
    return run.report_payload or {}
