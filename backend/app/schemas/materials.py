"""Material knowledge base schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class MaterialAliasRead(BaseModel):
    id: UUID
    alias: str
    alias_type: str

    model_config = {"from_attributes": True}


class MaterialSourceRead(BaseModel):
    id: UUID
    title: str
    publisher: str
    source_url: str
    document_type: str
    publication_date: str | None = None
    retrieval_date: str
    verification_status: str

    model_config = {"from_attributes": True}


class MaterialClassificationRead(BaseModel):
    id: UUID
    classification_type: str
    is_classified: bool
    regulatory_reference: str
    regulatory_version: str
    effective_from: str | None = None
    effective_until: str | None = None
    verification_status: str
    verified_at: str | None = None
    notes: str | None = None
    source: MaterialSourceRead | None = None

    model_config = {"from_attributes": True}


class MaterialSummary(BaseModel):
    id: UUID
    canonical_key: str
    standardized_name: str
    chemical_symbol: str | None = None
    chemical_formula: str | None = None
    atomic_number: int | None = None
    is_crm: bool = False
    is_srm: bool = False
    is_precious: bool = False
    verification_statuses: list[str] = []

    model_config = {"from_attributes": True}


class MaterialDetail(MaterialSummary):
    description: str | None = None
    manually_verified: bool = False
    created_at: datetime
    updated_at: datetime
    aliases: list[MaterialAliasRead] = []
    classifications: list[MaterialClassificationRead] = []
    sources: list[MaterialSourceRead] = []


class MaterialListResponse(BaseModel):
    items: list[MaterialSummary]
    total: int
    limit: int
    offset: int


class MaterialSearchHit(BaseModel):
    material: MaterialSummary
    score: float
    match_reason: str


class MaterialSearchResponse(BaseModel):
    query: str
    matches: list[MaterialSearchHit]
    ambiguous: bool = False


class RegulatoryVersionRead(BaseModel):
    id: UUID
    name: str
    regulation_reference: str
    version: str
    effective_from: str | None = None
    effective_until: str | None = None
    source_url: str
    status: str

    model_config = {"from_attributes": True}


class MaterialStatistics(BaseModel):
    materials: int
    crm: int
    srm: int
    precious: int
    aliases: int
    sources: int
    regulatory_versions: int


class ImportReportRead(BaseModel):
    materials_created: int
    materials_skipped: int
    materials_protected: int
    aliases_created: int
    classifications_created: int
    classifications_skipped: int
    sources_created: int
    regulatory_versions_created: int
    errors: list[str] = Field(default_factory=list)
