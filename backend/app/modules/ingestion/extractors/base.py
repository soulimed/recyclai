"""Shared extraction result type."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ExtractionResult:
    extractor: str
    page_count: int | None = None
    row_count: int | None = None
    column_count: int | None = None
    image_width: int | None = None
    image_height: int | None = None
    text_preview: str | None = None
    ocr_required: bool = False
    normalized_reference: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)
