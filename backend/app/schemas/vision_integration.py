"""Phase 4B vision-integration schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ReviewDetectionRequest(BaseModel):
    action: str = Field(
        description="confirm|reject|mark_unidentified|correct_ocr|retry_identification"
    )
    component_id: UUID | None = None
    match_id: UUID | None = None
    corrected_ocr: str | None = None
    notes: str | None = None


class VisionMatchRead(BaseModel):
    id: UUID
    component_id: UUID | None = None
    rank: int
    matching_method: str
    match_score: float
    manufacturer_name: str | None = None
    part_number: str | None = None
    evidence: dict[str, Any] | None = None
    uncertainty_reason: str | None = None
    is_selected: bool

    model_config = {"from_attributes": True}


class VisionReviewRead(BaseModel):
    id: UUID
    action: str
    selected_component_id: UUID | None = None
    original_ocr_text: str | None = None
    corrected_ocr_text: str | None = None
    previous_status: str | None = None
    new_status: str | None = None
    notes: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class VisualBOMLineRead(BaseModel):
    id: UUID
    detection_id: UUID
    component_id: UUID | None = None
    group_key: str | None = None
    quantity: int
    detection_class: str
    ocr_text: str | None = None
    ocr_confidence: float | None = None
    detection_confidence: float
    identification_confidence: float | None = None
    identification_status: str
    review_status: str
    manufacturer: str | None = None
    part_number: str | None = None
    bounding_box: dict[str, Any] | None = None
    crop_path: str | None = None
    evidence: dict[str, Any] | None = None
    bom_line_id: UUID | None = None

    model_config = {"from_attributes": True}


class VisualBOMRead(BaseModel):
    id: UUID
    pcb_analysis_id: UUID
    status: str
    summary: dict[str, Any] | None = None
    bom_analysis_id: UUID | None = None
    transferred_at: str | None = None
    created_at: datetime
    lines: list[VisualBOMLineRead] = []

    model_config = {"from_attributes": True}


class TransferRequest(BaseModel):
    board_name: str | None = None
    only_confirmed: bool = True
    auto_analyze: bool = True
