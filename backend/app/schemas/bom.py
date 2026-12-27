"""BOM analysis API schemas — Phase 3."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ColumnMapping(BaseModel):
    part_number: str | None = None
    manufacturer: str | None = None
    quantity: str | None = None
    description: str | None = None
    reference_designators: str | None = None


class BOMImportOptions(BaseModel):
    board_name: str | None = None
    board_id: UUID | None = None
    project_id: UUID | None = None
    column_mapping: ColumnMapping | None = None
    auto_analyze: bool = False


class BoardRead(BaseModel):
    id: UUID
    name: str
    description: str | None = None
    project_id: UUID

    model_config = {"from_attributes": True}


class BOMLineRead(BaseModel):
    id: UUID
    row_number: int
    original_part_number: str | None = None
    normalized_part_number: str | None = None
    manufacturer: str | None = None
    description: str | None = None
    quantity: str | None = None
    quantity_value: float | None = None
    reference_designators: str | None = None
    identification_status: str
    validation_status: str
    error_message: str | None = None
    component_id: UUID | None = None
    candidate_ids: list | None = None
    resolution_notes: str | None = None

    model_config = {"from_attributes": True}


class BOMAnalysisSummary(BaseModel):
    id: UUID
    board_id: UUID
    analysis_status: str
    source_file_id: UUID | None = None
    total_rows: int
    valid_rows: int
    invalid_rows: int
    identified_components: int
    unidentified_components: int
    completed_at: str | None = None
    created_at: datetime
    board: BoardRead | None = None

    model_config = {"from_attributes": True}


class BOMAnalysisDetail(BOMAnalysisSummary):
    column_mapping: dict[str, Any] | None = None
    validation_report: dict[str, Any] | None = None
    summary_snapshot: dict[str, Any] | None = None
    materials_snapshot: dict[str, Any] | None = None
    report_payload: dict[str, Any] | None = None
    lines: list[BOMLineRead] = []


class BOMListResponse(BaseModel):
    items: list[BOMAnalysisSummary]
    total: int
    limit: int
    offset: int


class ResolveLineRequest(BaseModel):
    line_id: UUID
    action: str = Field(description="select_candidate|mark_not_found")
    component_id: UUID | None = None
    notes: str | None = None
