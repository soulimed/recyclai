"""Component intelligence schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class IdentifyRequestBody(BaseModel):
    manufacturer: str | None = None
    part_number: str | None = None
    markings: str | None = None
    component_category: str | None = None
    register_if_missing: bool = True
    attach_synthetic_materials: bool = True


class BatchIdentifyRequest(BaseModel):
    items: list[IdentifyRequestBody] = Field(min_length=1)


class ReviewRequest(BaseModel):
    action: str = Field(description="confirm|reject|select_candidate|needs_review")
    reviewer_notes: str | None = None
    selected_candidate_id: UUID | None = None


class DeclarationIngestRequest(BaseModel):
    materials: list[dict]
    declaration_type: str = "MANUFACTURER_DECLARATION"
    document_reference: str | None = None


class ManufacturerRead(BaseModel):
    id: UUID
    name: str
    normalized_name: str
    website: str | None = None

    model_config = {"from_attributes": True}


class ComponentMaterialRead(BaseModel):
    id: UUID
    original_material_name: str
    material_id: UUID | None = None
    mass_fraction: str | None = None
    mass_value: str | None = None
    unit: str | None = None
    evidence_type: str
    confidence: str
    estimation_status: str
    verification_status: str
    unresolved: bool
    mapping_notes: str | None = None
    crm: bool | None = None
    srm: bool | None = None
    precious: bool | None = None

    model_config = {"from_attributes": True}


class ComponentEvidenceRead(BaseModel):
    id: UUID
    evidence_type: str
    document_page: int | None = None
    extracted_text: str | None = None
    verification_status: str
    confidence: str
    provider_name: str | None = None
    source_url: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ComponentDatasheetRead(BaseModel):
    id: UUID
    title: str
    source_url: str | None = None
    document_version: str | None = None
    retrieval_date: str | None = None
    extraction_status: str
    verification_status: str

    model_config = {"from_attributes": True}


class ComponentReviewRead(BaseModel):
    id: UUID
    action: str
    reviewer_notes: str | None = None
    previous_status: str | None = None
    new_status: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ComponentSummary(BaseModel):
    id: UUID
    part_number: str
    normalized_part_number: str
    component_name: str | None = None
    component_category: str | None = None
    package_type: str | None = None
    identification_status: str
    is_synthetic_fixture: bool
    manufacturer: ManufacturerRead | None = None

    model_config = {"from_attributes": True}


class ComponentDetail(ComponentSummary):
    description: str | None = None
    component_family: str | None = None
    markings: str | None = None
    technical_specifications: dict | None = None
    created_at: datetime
    updated_at: datetime
    datasheets: list[ComponentDatasheetRead] = []
    materials: list[ComponentMaterialRead] = []
    evidence: list[ComponentEvidenceRead] = []
    reviews: list[ComponentReviewRead] = []


class ComponentListResponse(BaseModel):
    items: list[ComponentSummary]
    total: int
    limit: int
    offset: int


class IdentifyResponse(BaseModel):
    status: str
    message: str | None = None
    component: ComponentDetail | None = None
    candidates: list[ComponentSummary] = []
    provider_notes: list[dict] = []
