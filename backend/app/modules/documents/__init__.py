"""MODULE D — Datasheet and document intelligence (Phase 8B active for text extraction)."""

from app.modules.documents.datasheet_extraction import (
    extract_datasheet_fields,
    extract_datasheet_from_pdf,
)


def module_status() -> dict[str, str]:
    return {
        "module": "documents",
        "status": "active",
        "phase": "8b",
        "capability": "datasheet_text_field_extraction",
        "note": "Composition still requires structured declaration ingest; mass never inferred from dimensions.",
    }


__all__ = ["module_status", "extract_datasheet_fields", "extract_datasheet_from_pdf"]
