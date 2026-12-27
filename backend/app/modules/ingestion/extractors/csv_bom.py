"""CSV BOM parsing."""

from __future__ import annotations

import csv
from pathlib import Path

from app.modules.ingestion.errors import IngestionError
from app.modules.ingestion.extractors.base import ExtractionResult


def extract_csv_bom(path: Path) -> ExtractionResult:
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raw = path.read_text(encoding="latin-1")
    except Exception as exc:  # noqa: BLE001
        raise IngestionError(f"Failed to read CSV: {exc}") from exc

    if not raw.strip():
        raise IngestionError("CSV BOM is empty.")

    sample = raw[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel

    reader = csv.reader(raw.splitlines(), dialect)
    rows = list(reader)
    if not rows:
        raise IngestionError("CSV BOM has no rows.")
    headers = [cell.strip() for cell in rows[0]]
    data_rows = [row for row in rows[1:] if any(cell.strip() for cell in row)]
    preview_lines = [", ".join(headers)]
    for row in data_rows[:5]:
        preview_lines.append(", ".join(row))
    return ExtractionResult(
        extractor="csv",
        row_count=len(data_rows),
        column_count=len(headers),
        text_preview="\n".join(preview_lines)[:2000],
        ocr_required=False,
        extra={"headers": headers, "delimiter": getattr(dialect, "delimiter", ",")},
    )
