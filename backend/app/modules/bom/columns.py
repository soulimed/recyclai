"""BOM column detection and mapping."""

from __future__ import annotations

from dataclasses import dataclass, field

PART_NUMBER_ALIASES = {
    "part number",
    "partnumber",
    "part_number",
    "mpn",
    "reference",
    "component",
    "manufacturer part number",
    "manufacturer_part_number",
    "pn",
    "part no",
    "part no.",
    "part#",
}

MANUFACTURER_ALIASES = {
    "manufacturer",
    "vendor",
    "brand",
    "supplier",
    "mfr",
    "mfg",
}

QUANTITY_ALIASES = {
    "quantity",
    "qty",
    "count",
    "number",
    "qty.",
}

DESCRIPTION_ALIASES = {
    "description",
    "component description",
    "item description",
    "desc",
}

REFDES_ALIASES = {
    "reference designator",
    "reference designators",
    "designator",
    "designators",
    "refdes",
    "ref des",
    "ref",
}

FIELD_ALIASES = {
    "part_number": PART_NUMBER_ALIASES,
    "manufacturer": MANUFACTURER_ALIASES,
    "quantity": QUANTITY_ALIASES,
    "description": DESCRIPTION_ALIASES,
    "reference_designators": REFDES_ALIASES,
}


@dataclass
class ColumnDetectionResult:
    mapping: dict[str, str | None] = field(default_factory=dict)
    ambiguous: dict[str, list[str]] = field(default_factory=dict)
    unmapped_headers: list[str] = field(default_factory=list)
    confidence: str = "high"


def _norm_header(header: str) -> str:
    return " ".join(header.strip().lower().replace("_", " ").replace("-", " ").split())


def detect_columns(headers: list[str]) -> ColumnDetectionResult:
    normalized = {_norm_header(h): h for h in headers if h and str(h).strip()}
    mapping: dict[str, str | None] = {field: None for field in FIELD_ALIASES}
    ambiguous: dict[str, list[str]] = {}
    used: set[str] = set()

    for field_name, aliases in FIELD_ALIASES.items():
        hits = [original for norm, original in normalized.items() if norm in aliases]
        if len(hits) == 1:
            mapping[field_name] = hits[0]
            used.add(hits[0])
        elif len(hits) > 1:
            ambiguous[field_name] = hits
            mapping[field_name] = None

    unmapped = [h for h in headers if h and h not in used and h not in sum(ambiguous.values(), [])]
    confidence = "high"
    if ambiguous or mapping.get("part_number") is None:
        confidence = "low"
    elif mapping.get("quantity") is None or mapping.get("manufacturer") is None:
        confidence = "medium"

    return ColumnDetectionResult(
        mapping=mapping,
        ambiguous=ambiguous,
        unmapped_headers=unmapped,
        confidence=confidence,
    )


def apply_manual_mapping(
    headers: list[str],
    manual: dict[str, str | None],
) -> dict[str, str | None]:
    header_set = {h for h in headers if h}
    resolved = {field: None for field in FIELD_ALIASES}
    for field_name in FIELD_ALIASES:
        value = manual.get(field_name)
        if value and value in header_set:
            resolved[field_name] = value
    return resolved
