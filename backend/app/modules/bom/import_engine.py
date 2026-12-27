"""BOM file reading and row validation."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from app.modules.bom.columns import (
    ColumnDetectionResult,
    apply_manual_mapping,
    detect_columns,
)
from app.modules.identification.normalize import normalize_manufacturer, normalize_part_number


@dataclass
class RawBOMRow:
    row_number: int
    values: dict[str, Any]


@dataclass
class ValidatedBOMRow:
    row_number: int
    original_part_number: str | None
    normalized_part_number: str | None
    manufacturer: str | None
    description: str | None
    quantity_raw: str | None
    quantity_value: float | None
    reference_designators: str | None
    validation_status: str
    error_message: str | None = None
    is_duplicate: bool = False


@dataclass
class BOMImportResult:
    headers: list[str]
    detection: ColumnDetectionResult
    mapping: dict[str, str | None]
    rows: list[ValidatedBOMRow] = field(default_factory=list)
    validation_report: dict[str, Any] = field(default_factory=dict)


def read_bom_table(path: Path) -> tuple[list[str], list[list[Any]]]:
    suffix = path.suffix.lower()
    if suffix == ".xlsx":
        return _read_xlsx(path)
    if suffix == ".csv":
        return _read_csv(path)
    raise ValueError(f"Unsupported BOM format: {suffix}. Use .xlsx or .csv.")


def _read_xlsx(path: Path) -> tuple[list[str], list[list[Any]]]:
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        sheet = wb.active
        rows = list(sheet.iter_rows(values_only=True))
        if not rows:
            raise ValueError("Excel BOM is empty.")
        headers = [str(c).strip() if c is not None else "" for c in rows[0]]
        data = [list(r) for r in rows[1:]]
        return headers, data
    finally:
        wb.close()


def _read_csv(path: Path) -> tuple[list[str], list[list[Any]]]:
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raw = path.read_text(encoding="latin-1")
    if not raw.strip():
        raise ValueError("CSV BOM is empty.")
    sample = raw[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(raw), dialect)
    rows = list(reader)
    if not rows:
        raise ValueError("CSV BOM has no rows.")
    headers = [c.strip() for c in rows[0]]
    data = [list(r) for r in rows[1:]]
    return headers, data


def _cell(row: list[Any], index: int | None) -> str | None:
    if index is None or index < 0 or index >= len(row):
        return None
    value = row[index]
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _parse_quantity(raw: str | None) -> tuple[float | None, str | None]:
    if raw is None or raw == "":
        return None, "Missing quantity"
    cleaned = raw.replace(",", "").strip()
    try:
        value = float(cleaned)
    except ValueError:
        return None, f"Invalid quantity: {raw}"
    if value < 0:
        return None, f"Negative quantity: {raw}"
    return value, None


def import_bom(
    path: Path,
    *,
    manual_mapping: dict[str, str | None] | None = None,
) -> BOMImportResult:
    headers, data_rows = read_bom_table(path)
    detection = detect_columns(headers)
    mapping = (
        apply_manual_mapping(headers, manual_mapping)
        if manual_mapping
        else dict(detection.mapping)
    )
    if manual_mapping:
        # Fill gaps from auto-detect when user left fields unset
        for key, value in detection.mapping.items():
            if mapping.get(key) is None and value is not None:
                mapping[key] = value

    header_index = {h: i for i, h in enumerate(headers)}
    field_index = {
        field: header_index.get(col) if col else None for field, col in mapping.items()
    }

    validated: list[ValidatedBOMRow] = []
    seen_keys: dict[str, int] = {}
    issues: list[dict[str, Any]] = []

    for offset, row in enumerate(data_rows, start=2):
        if not any(c is not None and str(c).strip() for c in row):
            issues.append({"row": offset, "issue": "empty_row", "message": "Empty row retained as invalid"})
            validated.append(
                ValidatedBOMRow(
                    row_number=offset,
                    original_part_number=None,
                    normalized_part_number=None,
                    manufacturer=None,
                    description=None,
                    quantity_raw=None,
                    quantity_value=None,
                    reference_designators=None,
                    validation_status="invalid",
                    error_message="Empty row",
                )
            )
            continue

        part = _cell(row, field_index.get("part_number"))
        mfr = _cell(row, field_index.get("manufacturer"))
        desc = _cell(row, field_index.get("description"))
        qty_raw = _cell(row, field_index.get("quantity"))
        refdes = _cell(row, field_index.get("reference_designators"))
        qty_value, qty_error = _parse_quantity(qty_raw)

        errors: list[str] = []
        if not part:
            errors.append("Missing part number")
        if qty_error:
            errors.append(qty_error)
        if not mfr:
            errors.append("Missing manufacturer")

        status = "valid"
        if errors and (not part or qty_error):
            status = "invalid"
        elif errors:
            status = "warning"

        norm_pn = normalize_part_number(part) if part else None
        norm_mfr = normalize_manufacturer(mfr) if mfr else ""
        key = f"{norm_mfr}:{norm_pn or ''}"
        is_duplicate = False
        if key in seen_keys and norm_pn:
            is_duplicate = True
            if status == "valid":
                status = "duplicate"
            errors.append(f"Duplicate of row {seen_keys[key]}")
        elif norm_pn:
            seen_keys[key] = offset

        error_message = "; ".join(errors) if errors else None
        if error_message:
            issues.append({"row": offset, "issue": status, "message": error_message})

        validated.append(
            ValidatedBOMRow(
                row_number=offset,
                original_part_number=part,
                normalized_part_number=norm_pn,
                manufacturer=mfr,
                description=desc,
                quantity_raw=qty_raw,
                quantity_value=qty_value,
                reference_designators=refdes,
                validation_status=status,
                error_message=error_message,
                is_duplicate=is_duplicate,
            )
        )

    valid_count = sum(1 for r in validated if r.validation_status in {"valid", "warning", "duplicate"})
    invalid_count = sum(1 for r in validated if r.validation_status == "invalid")
    report = {
        "total_rows": len(validated),
        "valid_rows": valid_count,
        "invalid_rows": invalid_count,
        "duplicate_rows": sum(1 for r in validated if r.is_duplicate),
        "missing_part_numbers": sum(1 for r in validated if not r.original_part_number),
        "missing_manufacturers": sum(
            1 for r in validated if r.original_part_number and not r.manufacturer
        ),
        "column_detection": {
            "mapping": detection.mapping,
            "ambiguous": detection.ambiguous,
            "unmapped_headers": detection.unmapped_headers,
            "confidence": detection.confidence,
        },
        "applied_mapping": mapping,
        "issues": issues,
    }
    return BOMImportResult(
        headers=headers,
        detection=detection,
        mapping=mapping,
        rows=validated,
        validation_report=report,
    )
