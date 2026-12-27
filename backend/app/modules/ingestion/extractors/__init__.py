"""Document extractors for Phase 1A."""

from app.modules.ingestion.extractors.base import ExtractionResult
from app.modules.ingestion.extractors.component_ref import extract_component_reference
from app.modules.ingestion.extractors.csv_bom import extract_csv_bom
from app.modules.ingestion.extractors.excel_bom import extract_excel_bom
from app.modules.ingestion.extractors.image_meta import extract_image_metadata
from app.modules.ingestion.extractors.pdf_text import extract_pdf

__all__ = [
    "ExtractionResult",
    "extract_component_reference",
    "extract_csv_bom",
    "extract_excel_bom",
    "extract_image_metadata",
    "extract_pdf",
]
