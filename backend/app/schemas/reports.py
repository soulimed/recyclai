"""Reporting API schemas — Phase 6A."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ReportGenerateRequest(BaseModel):
    report_type: str = Field(
        description="bom_analysis | visual_pcb | material_inventory | comprehensive"
    )
    format: str = Field(description="xlsx | pdf | json")
    bom_analysis_id: UUID | None = None
    visual_bom_id: UUID | None = None
    pcb_analysis_id: UUID | None = None
    estimation_run_id: UUID | None = None
    title: str | None = None


class ReportPreviewRequest(BaseModel):
    report_type: str
    bom_analysis_id: UUID | None = None
    visual_bom_id: UUID | None = None
    pcb_analysis_id: UUID | None = None
    estimation_run_id: UUID | None = None
    title: str | None = None


class GeneratedReportSummary(BaseModel):
    id: UUID
    report_type: str
    format: str
    schema_version: str
    status: str
    title: str
    bom_analysis_id: UUID | None
    visual_bom_id: UUID | None
    pcb_analysis_id: UUID | None
    estimation_run_id: UUID | None
    file_name: str | None
    file_size_bytes: int | None
    content_type: str | None
    warnings: list | None
    error_message: str | None
    generated_at: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class GeneratedReportDetail(GeneratedReportSummary):
    payload_snapshot: dict[str, Any] | None = None
    stored_path: str | None = None


class GeneratedReportListResponse(BaseModel):
    items: list[GeneratedReportSummary]
    total: int
    limit: int
    offset: int
