"""Excel BOM parsing via OpenPyXL."""

from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook

from app.modules.ingestion.errors import IngestionError
from app.modules.ingestion.extractors.base import ExtractionResult


def extract_excel_bom(path: Path) -> ExtractionResult:
    try:
        workbook = load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001
        raise IngestionError(f"Failed to open Excel workbook: {exc}") from exc

    try:
        sheet = workbook.active
        rows = list(sheet.iter_rows(values_only=True))
        if not rows:
            raise IngestionError("Excel BOM is empty.")
        headers = [str(cell).strip() if cell is not None else "" for cell in rows[0]]
        data_rows = [row for row in rows[1:] if any(cell is not None and str(cell).strip() for cell in row)]
        preview_lines = [", ".join(headers)]
        for row in data_rows[:5]:
            preview_lines.append(", ".join("" if c is None else str(c) for c in row))
        return ExtractionResult(
            extractor="openpyxl",
            row_count=len(data_rows),
            column_count=len(headers),
            text_preview="\n".join(preview_lines)[:2000],
            ocr_required=False,
            extra={
                "sheet_name": sheet.title,
                "headers": headers,
                "preview_row_count": min(5, len(data_rows)),
            },
        )
    finally:
        workbook.close()
