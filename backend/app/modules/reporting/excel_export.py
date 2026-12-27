"""Professional XLSX export for recyclai-report-v1 payloads."""

from __future__ import annotations

from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

HEADER_FILL = PatternFill("solid", fgColor="0F766E")
HEADER_FONT = Font(color="FFFFFF", bold=True)
WARN_FILL = PatternFill("solid", fgColor="FEF3C7")
UNKNOWN_FILL = PatternFill("solid", fgColor="FEE2E2")
EST_FILL = PatternFill("solid", fgColor="FFEDD5")
VERIFIED_FILL = PatternFill("solid", fgColor="D1FAE5")


def _style_header(ws: Worksheet, col_count: int) -> None:
    for col in range(1, col_count + 1):
        cell = ws.cell(1, col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def _autosize(ws: Worksheet, max_width: int = 40) -> None:
    for col in ws.columns:
        letter = get_column_letter(col[0].column)
        width = 12
        for cell in col[:80]:
            if cell.value is not None:
                width = min(max_width, max(width, len(str(cell.value)) + 2))
        ws.column_dimensions[letter].width = width


def _write_rows(ws: Worksheet, headers: list[str], rows: list[list[Any]]) -> None:
    ws.append(headers)
    for row in rows:
        ws.append(row)
    _style_header(ws, len(headers))
    _autosize(ws)


def _section_data(payload: dict[str, Any], key: str) -> dict[str, Any] | None:
    section = (payload.get("sections") or {}).get(key) or {}
    if not section.get("available"):
        return None
    return section.get("data")


def build_xlsx_bytes(payload: dict[str, Any]) -> bytes:
    wb = Workbook()

    # 1. Executive Summary
    ws = wb.active
    ws.title = "Executive Summary"
    ws.append(["Field", "Value"])
    ws.append(["Title", payload.get("title")])
    ws.append(["Report type", payload.get("report_type")])
    ws.append(["Schema version", payload.get("schema_version")])
    ws.append(["Generated at (UTC)", payload.get("generated_at")])
    for k, v in (payload.get("source_ids") or {}).items():
        ws.append([k, v or "NOT AVAILABLE"])
    indicators = ((payload.get("executive_summary") or {}).get("indicators")) or {}
    for k, v in indicators.items():
        if isinstance(v, dict):
            ws.append([k, str(v)])
        else:
            ws.append([k, v if v is not None else "NOT AVAILABLE"])
    ws.append([])
    ws.append(["Warnings"])
    for w in payload.get("warnings") or []:
        ws.append([w])
        ws.cell(ws.max_row, 1).fill = WARN_FILL
    ws.append([])
    ws.append(["Note", "Missing material quantities are UNKNOWN — never interpret blank as zero"])
    _style_header(ws, 2)
    _autosize(ws)

    # 2. BOM Components
    ws_bom = wb.create_sheet("BOM Components")
    bom = _section_data(payload, "bom")
    if bom is None:
        _write_rows(ws_bom, ["Status"], [["BOM section not available — not fabricated"]])
    else:
        rows = []
        for line in bom.get("component_inventory") or []:
            rows.append(
                [
                    line.get("row_number"),
                    line.get("part_number"),
                    line.get("manufacturer"),
                    line.get("quantity"),
                    "count",
                    line.get("identification_status"),
                    line.get("validation_status"),
                    line.get("component_id"),
                    line.get("reference_designators"),
                    line.get("error_message") or "",
                ]
            )
        _write_rows(
            ws_bom,
            [
                "Row",
                "Part number",
                "Manufacturer",
                "Quantity",
                "Unit",
                "Identification",
                "Validation",
                "Component ID",
                "Ref des",
                "Error / warning",
            ],
            rows or [["—", "No BOM lines", "", "", "", "", "", "", "", ""]],
        )
        for r_idx in range(2, ws_bom.max_row + 1):
            status = str(ws_bom.cell(r_idx, 6).value or "")
            val = str(ws_bom.cell(r_idx, 7).value or "")
            if status in {"NOT_FOUND", "AMBIGUOUS", "INVALID"} or val == "invalid":
                for c in range(1, 11):
                    ws_bom.cell(r_idx, c).fill = UNKNOWN_FILL

    # 3. Visual Detections
    ws_vis = wb.create_sheet("Visual Detections")
    visual = _section_data(payload, "visual_pcb")
    if visual is None:
        _write_rows(ws_vis, ["Status"], [["Visual PCB section not available — not fabricated"]])
    else:
        rows = []
        for d in visual.get("detections") or []:
            rows.append(
                [
                    d.get("detection_id"),
                    d.get("class"),
                    d.get("detection_confidence"),
                    d.get("identification_status"),
                    d.get("ocr_normalized") or d.get("ocr_raw"),
                    d.get("corrected_ocr"),
                    d.get("match_source"),
                    d.get("selected_component_id"),
                    d.get("last_review_action"),
                    d.get("crop_path"),
                ]
            )
        for line in visual.get("visual_bom_lines") or []:
            rows.append(
                [
                    line.get("detection_id"),
                    line.get("detection_class"),
                    "",
                    line.get("identification_status"),
                    line.get("ocr_text"),
                    "",
                    "visual_bom_line",
                    line.get("component_id"),
                    line.get("review_status"),
                    f"qty={line.get('quantity')} (detection count)",
                ]
            )
        _write_rows(
            ws_vis,
            [
                "Detection ID",
                "Class",
                "Det. confidence",
                "ID status",
                "OCR",
                "Corrected OCR",
                "Match source",
                "Component ID",
                "Review",
                "Artifact / note",
            ],
            rows or [["—", "No detections", "", "", "", "", "", "", "", ""]],
        )

    # 4. Material Inventory
    ws_mat = wb.create_sheet("Material Inventory")
    mat = _section_data(payload, "material_inventory")
    if mat is None:
        _write_rows(ws_mat, ["Status"], [["Material inventory not available — not fabricated"]])
    else:
        rows = []
        for m in mat.get("material_inventory") or []:
            rows.append(
                [
                    m.get("material_name"),
                    m.get("chemical_symbol"),
                    m.get("result_status"),
                    m.get("verified_mass_g"),
                    m.get("declared_mass_g"),
                    m.get("estimated_mass_g"),
                    m.get("range_low_g"),
                    m.get("range_high_g"),
                    "g",
                    m.get("unknown"),
                    m.get("component_instance_count"),
                    m.get("result_id"),
                ]
            )
        _write_rows(
            ws_mat,
            [
                "Material",
                "Symbol",
                "Status",
                "Verified mass (g)",
                "Declared mass (g)",
                "Estimated mass (g)",
                "Range low (g)",
                "Range high (g)",
                "Unit",
                "Unknown flag",
                "Component instances",
                "Result ID",
            ],
            rows or [["—", "", "UNKNOWN", "", "", "", "", "", "g", True, "", ""]],
        )
        for r_idx in range(2, ws_mat.max_row + 1):
            status = str(ws_mat.cell(r_idx, 3).value or "").upper()
            if status == "ESTIMATED":
                for c in range(1, 13):
                    ws_mat.cell(r_idx, c).fill = EST_FILL
            elif status == "VERIFIED":
                for c in range(1, 13):
                    ws_mat.cell(r_idx, c).fill = VERIFIED_FILL
            elif status in {"UNKNOWN", "PARTIALLY_KNOWN", "REQUIRES_REVIEW"} or ws_mat.cell(
                r_idx, 10
            ).value in {True, "True", "true"}:
                for c in range(1, 13):
                    ws_mat.cell(r_idx, c).fill = UNKNOWN_FILL

    # 5. CRM-SRM-Precious
    ws_crm = wb.create_sheet("CRM-SRM-Precious")
    if mat is None:
        _write_rows(ws_crm, ["Status"], [["Not available"]])
    else:
        rows = []
        for label, key in (("CRM", "crm_materials"), ("SRM", "srm_materials"), ("Precious", "precious_materials")):
            for m in mat.get(key) or []:
                rows.append(
                    [
                        label,
                        m.get("material_name"),
                        m.get("chemical_symbol"),
                        m.get("result_status"),
                        m.get("verified_mass_g"),
                        m.get("declared_mass_g"),
                        m.get("estimated_mass_g"),
                        "g",
                    ]
                )
        _write_rows(
            ws_crm,
            [
                "Class",
                "Material",
                "Symbol",
                "Status",
                "Verified (g)",
                "Declared (g)",
                "Estimated (g)",
                "Unit",
            ],
            rows or [["—", "No CRM/SRM/precious rows in this run", "", "", "", "", "", ""]],
        )

    # 6. Evidence and Sources
    ws_ev = wb.create_sheet("Evidence and Sources")
    evidence = _section_data(payload, "evidence_and_sources") or {}
    ws_ev.append(["Item", "Value"])
    ws_ev.append(["Material provenance note", evidence.get("material_provenance_note")])
    sources = evidence.get("bom_sources") or []
    if isinstance(sources, list):
        for s in sources:
            ws_ev.append(["BOM source", s])
    artifacts = evidence.get("vision_artifacts") or {}
    for k, v in artifacts.items():
        ws_ev.append([k, v or "NOT AVAILABLE"])
    if mat:
        for m in (mat.get("material_inventory") or [])[:200]:
            prov = m.get("provenance") or {}
            ws_ev.append(
                [
                    f"Material {m.get('material_name')}",
                    str(prov)[:2000],
                ]
            )
    _style_header(ws_ev, 2)
    _autosize(ws_ev, max_width=60)

    # 7. Coverage and Limitations
    ws_cov = wb.create_sheet("Coverage and Limitations")
    cov_sec = _section_data(payload, "coverage_and_limitations") or {}
    ws_cov.append(["Metric", "Value"])
    coverage = cov_sec.get("material_coverage") or (mat or {}).get("coverage") or {}
    if isinstance(coverage, dict):
        for k, v in coverage.items():
            ws_cov.append([k, v if v is not None else "NOT AVAILABLE"])
    for w in cov_sec.get("warnings") or payload.get("warnings") or []:
        ws_cov.append(["Warning", w])
        ws_cov.cell(ws_cov.max_row, 2).fill = WARN_FILL
    for lim in cov_sec.get("limitations") or []:
        ws_cov.append(["Limitation", lim])
    _style_header(ws_cov, 2)
    _autosize(ws_cov)

    # 8. Methodology
    ws_meth = wb.create_sheet("Methodology")
    meth = payload.get("methodology") or {}
    ws_meth.append(["Key", "Value"])
    for k, v in meth.items():
        if isinstance(v, list):
            for item in v:
                ws_meth.append([k, item])
        else:
            ws_meth.append([k, v])
    _style_header(ws_meth, 2)
    _autosize(ws_meth, max_width=80)

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
