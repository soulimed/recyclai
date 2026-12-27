"""Upload and analysis schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class AnalysisCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    input_type: str = Field(default="mixed", max_length=64)
    notes: str | None = None


class AnalysisRead(BaseModel):
    id: UUID
    project_id: UUID
    title: str
    status: str
    input_type: str
    notes: str | None
    created_at: datetime
    updated_at: datetime
    file_count: int = 0

    model_config = {"from_attributes": True}


class ExtractedMetadataRead(BaseModel):
    id: UUID
    extractor: str
    page_count: int | None = None
    row_count: int | None = None
    column_count: int | None = None
    image_width: int | None = None
    image_height: int | None = None
    text_preview: str | None = None
    ocr_required: bool = False
    normalized_reference: str | None = None
    extra: dict | None = None

    model_config = {"from_attributes": True}


class IngestionJobRead(BaseModel):
    id: UUID
    status: str
    error_message: str | None = None
    started_at: str | None = None
    finished_at: str | None = None

    model_config = {"from_attributes": True}


class UploadedFileRead(BaseModel):
    id: UUID
    analysis_id: UUID
    original_filename: str
    sanitized_filename: str
    content_type: str
    detected_content_type: str
    size_bytes: int
    sha256: str
    file_kind: str
    status: str
    error_message: str | None = None
    duplicate_of_id: UUID | None = None
    created_at: datetime
    updated_at: datetime
    extracted_metadata: ExtractedMetadataRead | None = None
    ingestion_jobs: list[IngestionJobRead] = []

    model_config = {"from_attributes": True}


class ComponentReferenceCreate(BaseModel):
    analysis_id: UUID
    reference: str = Field(min_length=1, max_length=512)


class ErrorResponse(BaseModel):
    detail: str
    code: str | None = None
