"""PDF text extraction via PyMuPDF."""

from __future__ import annotations

from pathlib import Path

import fitz

from app.modules.ingestion.errors import IngestionError
from app.modules.ingestion.extractors.base import ExtractionResult


def extract_pdf(path: Path) -> ExtractionResult:
    try:
        document = fitz.open(path)
    except Exception as exc:  # noqa: BLE001
        raise IngestionError(f"Failed to open PDF: {exc}") from exc

    try:
        page_count = document.page_count
        texts: list[str] = []
        for index in range(page_count):
            page = document.load_page(index)
            texts.append(page.get_text("text") or "")
        joined = "\n".join(texts).strip()
        ocr_required = page_count > 0 and len(joined) < 20
        preview = joined[:2000] if joined else None
        if ocr_required and not joined:
            # Explicit signal — not a silent empty success
            return ExtractionResult(
                extractor="pymupdf",
                page_count=page_count,
                text_preview=None,
                ocr_required=True,
                extra={
                    "message": "No extractable text found. OCR is required for this scanned or image-based PDF.",
                    "has_text": False,
                },
            )
        return ExtractionResult(
            extractor="pymupdf",
            page_count=page_count,
            text_preview=preview,
            ocr_required=ocr_required,
            extra={"has_text": bool(joined), "char_count": len(joined)},
        )
    finally:
        document.close()
