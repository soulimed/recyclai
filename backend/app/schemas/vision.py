"""Vision API schemas — Phase 4A."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class AnalyzeVisionRequest(BaseModel):
    source_file_id: UUID | None = None
    analysis_id: UUID | None = None


class OCRResultRead(BaseModel):
    id: UUID
    detection_id: UUID
    raw_text: str | None = None
    normalized_text: str | None = None
    ocr_confidence: float | None = None
    recognition_status: str
    text_regions: list | None = None
    engine: str | None = None

    model_config = {"from_attributes": True}


class VisionMatchBrief(BaseModel):
    id: UUID
    component_id: UUID | None = None
    rank: int
    matching_method: str
    match_score: float
    manufacturer_name: str | None = None
    part_number: str | None = None
    uncertainty_reason: str | None = None
    is_selected: bool

    model_config = {"from_attributes": True}


class DetectionRead(BaseModel):
    id: UUID
    detection_class: str
    bounding_box: dict[str, Any]
    detection_confidence: float
    crop_path: str | None = None
    class_source: str
    identification_status: str = "DETECTED"
    identification_confidence: float | None = None
    selected_component_id: UUID | None = None
    match_source: str | None = None
    corrected_ocr_text: str | None = None
    ocr_results: list[OCRResultRead] = []
    matches: list[VisionMatchBrief] = []

    model_config = {"from_attributes": True}


class VisionAnalysisSummary(BaseModel):
    id: UUID
    analysis_id: UUID | None = None
    source_file_id: UUID
    processing_status: str
    model_version: str | None = None
    dataset_version: str | None = None
    mode: str
    message: str | None = None
    inference_ms: float | None = None
    completed_at: str | None = None
    created_at: datetime
    detection_count: int = 0

    model_config = {"from_attributes": True}


class VisionAnalysisDetail(VisionAnalysisSummary):
    processed_image_path: str | None = None
    overlay_image_path: str | None = None
    image_meta: dict[str, Any] | None = None
    detections: list[DetectionRead] = []
    disclaimer: str = Field(
        default=(
            "Computer vision identifies visible categories and markings only. "
            "It does not chemically identify materials. Detection confidence, OCR confidence, "
            "and component identification confidence are separate measures."
        )
    )


class VisionListResponse(BaseModel):
    items: list[VisionAnalysisSummary]
    total: int
    limit: int
    offset: int
