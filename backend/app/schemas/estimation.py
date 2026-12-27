"""Material estimation API schemas — Phase 5."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ComponentMassCreate(BaseModel):
    original_value: str
    original_unit: str
    source_type: str
    verification_status: str
    source_reference: str | None = None
    extraction_method: str | None = None
    uncertainty_notes: str | None = None
    provenance: dict[str, Any] | None = None
    activate: bool = True


class ComponentMassRead(BaseModel):
    id: UUID
    component_id: UUID
    original_value: str
    original_unit: str
    normalized_value_g: float | None
    source_type: str
    source_reference: str | None
    verification_status: str
    extraction_method: str | None
    uncertainty_notes: str | None
    is_active: bool
    provenance: dict[str, Any] | None
    created_at: datetime

    model_config = {"from_attributes": True}


class CompositionEvidenceCreate(BaseModel):
    original_material_name: str
    composition_kind: str = Field(
        description="absolute_mass | mass_fraction | percentage | range | presence_only | unknown"
    )
    source_type: str
    verification_status: str
    original_value: str | None = None
    original_unit: str | None = None
    material_id: UUID | None = None
    component_material_id: UUID | None = None
    source_reference: str | None = None
    extraction_method: str | None = None
    provenance: dict[str, Any] | None = None


class CompositionEvidenceRead(BaseModel):
    id: UUID
    component_id: UUID
    material_id: UUID | None
    component_material_id: UUID | None
    original_material_name: str
    composition_kind: str
    original_value: str | None
    original_unit: str | None
    normalized_fraction: float | None
    range_low_fraction: float | None
    range_high_fraction: float | None
    absolute_mass_g: float | None
    source_type: str
    source_reference: str | None
    verification_status: str
    extraction_method: str | None
    is_active: bool
    provenance: dict[str, Any] | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ComponentEvidenceBundle(BaseModel):
    component_id: str
    mass: list[dict[str, Any]]
    composition: list[dict[str, Any]]


class EstimationRunRequest(BaseModel):
    bom_analysis_id: UUID | None = None
    visual_bom_id: UUID | None = None
    import_phase2_composition: bool = True


class EstimationResultRead(BaseModel):
    id: UUID
    material_id: UUID | None
    material_name: str
    chemical_symbol: str | None
    crm: bool | None
    srm: bool | None
    precious: bool | None
    result_status: str
    verified_mass_g: float | None
    declared_mass_g: float | None
    estimated_mass_g: float | None
    range_low_g: float | None
    range_high_g: float | None
    unknown: bool
    component_instance_count: float
    provenance: dict[str, Any] | None

    model_config = {"from_attributes": True}


class EstimationRunSummary(BaseModel):
    id: UUID
    bom_analysis_id: UUID | None
    visual_bom_id: UUID | None
    status: str
    methodology_version: str
    coverage: dict[str, Any] | None
    summary: dict[str, Any] | None
    completed_at: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class EstimationRunDetail(EstimationRunSummary):
    validation_report: dict[str, Any] | None = None
    report_payload: dict[str, Any] | None = None
    results: list[EstimationResultRead] = []


class EstimationRunListResponse(BaseModel):
    items: list[EstimationRunSummary]
    total: int
    limit: int
    offset: int


class CompareRunsRequest(BaseModel):
    run_a: UUID
    run_b: UUID


class InventorySummaryResponse(BaseModel):
    run_id: UUID
    coverage: dict[str, Any] | None
    summary: dict[str, Any] | None
    crm: list[EstimationResultRead]
    srm: list[EstimationResultRead]
    precious: list[EstimationResultRead]
    unknown_or_incomplete: list[EstimationResultRead]
    all_materials: list[EstimationResultRead]
