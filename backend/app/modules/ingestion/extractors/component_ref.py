"""Component reference normalization."""

from __future__ import annotations

import re
from pathlib import Path

from app.modules.ingestion.errors import IngestionError
from app.modules.ingestion.extractors.base import ExtractionResult

WHITESPACE = re.compile(r"\s+")
NON_ALNUM = re.compile(r"[^A-Z0-9\-_./]+")


def normalize_component_reference(raw: str) -> str:
    text = WHITESPACE.sub(" ", raw.strip().upper())
    text = NON_ALNUM.sub("", text.replace(" ", ""))
    return text


def extract_component_reference(path: Path | None = None, *, text: str | None = None) -> ExtractionResult:
    if text is None:
        if path is None:
            raise IngestionError("Component reference text is missing.")
        try:
            text = path.read_text(encoding="utf-8").strip()
        except Exception as exc:  # noqa: BLE001
            raise IngestionError(f"Failed to read component reference: {exc}") from exc
    if not text.strip():
        raise IngestionError("Component reference is empty.")
    normalized = normalize_component_reference(text)
    if len(normalized) < 2:
        raise IngestionError("Component reference is too short after normalization.")
    return ExtractionResult(
        extractor="component_ref",
        text_preview=text.strip()[:500],
        normalized_reference=normalized,
        ocr_required=False,
        extra={"raw_length": len(text.strip())},
    )
