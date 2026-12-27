"""Datasheet text intelligence — extract candidate fields with provenance tiers.

Never invents compositions or computes mass from package dimensions alone.
Works on already-extracted PDF text (PyMuPDF) or plain text fixtures.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any, Literal

EvidenceClass = Literal["explicit", "extracted_unverified", "inferred", "missing"]


@dataclass
class FieldHit:
    name: str
    value: str | None
    evidence_class: EvidenceClass
    source_page: int | None = None
    source_snippet: str | None = None
    notes: str | None = None


# Patterns favour manufacturer-style wording; matches remain unverified until review.
_PART_PATTERNS = [
    re.compile(r"(?i)\b(?:part\s*(?:number|no\.?|nr\.?)|orderable\s*part|device\s*marking)\s*[:#]?\s*([A-Z0-9][A-Z0-9\-_./]{2,})", re.M),
    re.compile(r"(?i)\bP/?N\s*[:#]?\s*([A-Z0-9][A-Z0-9\-_./]{2,})", re.M),
]
_MFR_PATTERNS = [
    re.compile(r"(?i)\b(?:manufacturer|manufactured\s+by|vendor)\s*[:#]?\s*([A-Za-z][A-Za-z0-9 &.\-]{1,80})", re.M),
]
_FAMILY_PATTERNS = [
    re.compile(r"(?i)\b(?:product\s+family|device\s+family|family)\s*[:#]?\s*([A-Za-z0-9][A-Za-z0-9 \-_/]{1,60})", re.M),
]
_PACKAGE_PATTERNS = [
    re.compile(
        r"(?i)\b(?:package|package\s+type|case)\s*[:#]?\s*"
        r"((?:SOIC|QFN|QFP|BGA|TSSOP|MSOP|SOT[\-]?\d+|DIP|LGA|CSP|DFN|TO[\-]?\d+)[A-Za-z0-9\-_]*)",
        re.M,
    ),
    re.compile(r"(?i)\b((?:SOIC|QFN|QFP|BGA|TSSOP|MSOP|SOT[\-]?\d+|DIP|TO[\-]?\d+)[\-]?\d*)\b", re.M),
]
_DIM_PATTERNS = [
    re.compile(
        r"(?i)\b(?:body\s+size|package\s+dimensions?|outline)\s*[:#]?\s*"
        r"([0-9]+(?:\.[0-9]+)?\s*[x×]\s*[0-9]+(?:\.[0-9]+)?(?:\s*[x×]\s*[0-9]+(?:\.[0-9]+)?)?\s*(?:mm|µm|um)?)",
        re.M,
    ),
]
# Mass only when explicitly labelled as weight/mass — never from dimensions.
_MASS_PATTERNS = [
    re.compile(
        r"(?i)\b(?:unit\s+)?(?:weight|mass)\s*(?:\(typ(?:ical)?\))?\s*[:#]?\s*"
        r"([0-9]+(?:\.[0-9]+)?\s*(?:mg|g|kg))\b",
        re.M,
    ),
]
_COMPLIANCE_PATTERNS = [
    (re.compile(r"(?i)\bRoHS\b(?:\s*(?:compliant|conform(?:ity|ant)?) )?"), "RoHS"),
    (re.compile(r"(?i)\bREACH\b"), "REACH"),
    (re.compile(r"(?i)\bhalogen[\-\s]?free\b"), "halogen-free"),
    (re.compile(r"(?i)\bIPC[\-\s]?1752A?\b"), "IPC-1752"),
]
_MATERIAL_SECTION = re.compile(
    r"(?i)(?:material\s+declaration|substance\s+content|composition)\s*[:\n](.{0,500})",
    re.S,
)


def _page_for_offset(pages: list[str], offset: int) -> int | None:
    cursor = 0
    for i, page in enumerate(pages, start=1):
        nxt = cursor + len(page) + 1
        if offset < nxt:
            return i
        cursor = nxt
    return None


def _first_match(patterns: list[re.Pattern[str]], text: str, pages: list[str]) -> FieldHit | None:
    for pat in patterns:
        m = pat.search(text)
        if not m:
            continue
        value = m.group(1).strip()
        snippet = text[max(0, m.start() - 40) : m.end() + 40].replace("\n", " ")
        return FieldHit(
            name="",
            value=value,
            evidence_class="extracted_unverified",
            source_page=_page_for_offset(pages, m.start()),
            source_snippet=snippet[:240],
            notes="Regex extraction from datasheet text — requires human verification.",
        )
    return None


def _missing(name: str, notes: str | None = None) -> FieldHit:
    return FieldHit(name=name, value=None, evidence_class="missing", notes=notes)


def extract_datasheet_fields(
    text: str,
    *,
    pages: list[str] | None = None,
    filename: str | None = None,
) -> dict[str, Any]:
    """Extract candidate fields from datasheet text.

    Returns a structured report. Does not persist. Does not invent mass from geometry.
    """
    page_list = pages if pages is not None else [text]
    joined = "\n".join(page_list) if pages is not None else text

    fields: dict[str, FieldHit] = {}

    part = _first_match(_PART_PATTERNS, joined, page_list)
    fields["part_number"] = part if part else _missing("part_number")
    if part:
        fields["part_number"].name = "part_number"

    mfr = _first_match(_MFR_PATTERNS, joined, page_list)
    fields["manufacturer"] = mfr if mfr else _missing("manufacturer")
    if mfr:
        fields["manufacturer"].name = "manufacturer"

    family = _first_match(_FAMILY_PATTERNS, joined, page_list)
    fields["component_family"] = family if family else _missing("component_family")
    if family:
        fields["component_family"].name = "component_family"

    package = _first_match(_PACKAGE_PATTERNS, joined, page_list)
    fields["package"] = package if package else _missing("package")
    if package:
        fields["package"].name = "package"

    dims = _first_match(_DIM_PATTERNS, joined, page_list)
    fields["dimensions"] = dims if dims else _missing("dimensions")
    if dims:
        fields["dimensions"].name = "dimensions"
        fields["dimensions"].notes = (
            "Dimensions extracted as text only. "
            "Do NOT convert package dimensions into component mass."
        )

    mass = _first_match(_MASS_PATTERNS, joined, page_list)
    if mass:
        mass.name = "component_mass"
        mass.notes = "Explicit weight/mass wording found — still unverified until review."
        fields["component_mass"] = mass
    else:
        fields["component_mass"] = _missing(
            "component_mass",
            notes=(
                "No explicit mass/weight statement found. "
                "Mass must not be inferred from package dimensions alone."
            ),
        )

    compliance: list[str] = []
    compliance_hits: list[FieldHit] = []
    for pat, label in _COMPLIANCE_PATTERNS:
        m = pat.search(joined)
        if m:
            compliance.append(label)
            compliance_hits.append(
                FieldHit(
                    name="environmental_compliance",
                    value=label,
                    evidence_class="extracted_unverified",
                    source_page=_page_for_offset(page_list, m.start()),
                    source_snippet=joined[max(0, m.start() - 30) : m.end() + 30].replace("\n", " ")[:240],
                    notes="Compliance keyword hit — confirm against official declaration.",
                )
            )
    fields["environmental_compliance"] = (
        FieldHit(
            name="environmental_compliance",
            value=", ".join(compliance) if compliance else None,
            evidence_class="extracted_unverified" if compliance else "missing",
            notes="Aggregated keyword hits" if compliance else "No compliance keywords found",
        )
    )

    material_decl = None
    mm = _MATERIAL_SECTION.search(joined)
    if mm:
        material_decl = FieldHit(
            name="material_declarations_text",
            value=mm.group(1).strip()[:500],
            evidence_class="extracted_unverified",
            source_page=_page_for_offset(page_list, mm.start()),
            source_snippet=mm.group(0)[:240].replace("\n", " "),
            notes="Free-text material section — ingest structured JSON/CSV/XLSX for KB mapping.",
        )
    else:
        material_decl = _missing(
            "material_declarations_text",
            notes="No material-declaration section detected in text.",
        )
    fields["material_declarations_text"] = material_decl

    # Filename stem as weak inferred part-number hint only when missing
    if fields["part_number"].evidence_class == "missing" and filename:
        stem = re.sub(r"\.[^.]+$", "", filename)
        if re.match(r"^[A-Z0-9][A-Z0-9\-_./]{2,}$", stem, re.I):
            fields["part_number"] = FieldHit(
                name="part_number",
                value=stem,
                evidence_class="inferred",
                notes="Inferred from filename only — not a manufacturer declaration.",
            )

    return {
        "schema_version": "recyclai-datasheet-extraction-v1",
        "filename": filename,
        "char_count": len(joined),
        "page_count": len(page_list),
        "fields": {k: asdict(v) for k, v in fields.items()},
        "compliance_hits": [asdict(h) for h in compliance_hits],
        "policy": {
            "mass_from_dimensions": "forbidden",
            "default_status": "extracted_unverified_until_review",
            "estimates_vs_declarations": "never auto-promote estimates to verified",
        },
    }


def extract_datasheet_from_pdf(path: Any) -> dict[str, Any]:
    """Open a PDF with PyMuPDF, extract text per page, then run field extraction."""
    from pathlib import Path

    import fitz

    pdf_path = Path(path)
    doc = fitz.open(pdf_path)
    try:
        pages = [(doc.load_page(i).get_text("text") or "") for i in range(doc.page_count)]
    finally:
        doc.close()
    return extract_datasheet_fields("\n".join(pages), pages=pages, filename=pdf_path.name)
