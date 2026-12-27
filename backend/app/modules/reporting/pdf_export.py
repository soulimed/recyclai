"""Professional PDF export for recyclai-report-v1 payloads."""

from __future__ import annotations

from io import BytesIO
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def _styles():
    base = getSampleStyleSheet()
    title = ParagraphStyle(
        "RecyclaiTitle",
        parent=base["Title"],
        fontSize=22,
        textColor=colors.HexColor("#0f766e"),
        alignment=TA_CENTER,
        spaceAfter=12,
    )
    h1 = ParagraphStyle(
        "RecyclaiH1",
        parent=base["Heading1"],
        fontSize=14,
        textColor=colors.HexColor("#134e4a"),
        spaceBefore=14,
        spaceAfter=8,
    )
    body = ParagraphStyle(
        "RecyclaiBody",
        parent=base["BodyText"],
        fontSize=9,
        leading=12,
        alignment=TA_LEFT,
    )
    warn = ParagraphStyle(
        "RecyclaiWarn",
        parent=body,
        textColor=colors.HexColor("#92400e"),
        backColor=colors.HexColor("#fef3c7"),
    )
    small = ParagraphStyle("RecyclaiSmall", parent=body, fontSize=8, textColor=colors.HexColor("#475569"))
    return {"title": title, "h1": h1, "body": body, "warn": warn, "small": small}


def _table(headers: list[str], rows: list[list[Any]], col_widths: list[float] | None = None) -> Table:
    data = [headers] + [[("" if c is None else str(c)) for c in row] for row in rows]
    t = Table(data, colWidths=col_widths, repeatRows=1)
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
    ]
    # Highlight estimated / unknown rows by status column when present
    status_idx = headers.index("Status") if "Status" in headers else None
    if status_idx is not None:
        for i, row in enumerate(rows, start=1):
            status = str(row[status_idx] if status_idx < len(row) else "").upper()
            if status == "ESTIMATED":
                style_cmds.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#ffedd5")))
            elif status in {"UNKNOWN", "PARTIALLY_KNOWN", "REQUIRES_REVIEW"}:
                style_cmds.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#fee2e2")))
            elif status == "VERIFIED":
                style_cmds.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#d1fae5")))
    t.setStyle(TableStyle(style_cmds))
    return t


def _section_data(payload: dict[str, Any], key: str) -> dict[str, Any] | None:
    section = (payload.get("sections") or {}).get(key) or {}
    if not section.get("available"):
        return None
    return section.get("data")


def build_pdf_bytes(payload: dict[str, Any]) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        title=payload.get("title") or "RECYCLAI Report",
    )
    styles = _styles()
    story: list[Any] = []

    # Title page
    story.append(Spacer(1, 2 * cm))
    story.append(Paragraph("RECYCLAI", styles["title"]))
    story.append(Paragraph(payload.get("title") or "Analysis Report", styles["h1"]))
    story.append(Paragraph(f"Schema: {payload.get('schema_version')}", styles["small"]))
    story.append(Paragraph(f"Generated: {payload.get('generated_at')}", styles["small"]))
    story.append(Paragraph(f"Type: {payload.get('report_type')}", styles["small"]))
    story.append(Spacer(1, 0.5 * cm))
    for k, v in (payload.get("source_ids") or {}).items():
        story.append(Paragraph(f"{k}: {v or 'NOT AVAILABLE'}", styles["small"]))
    story.append(Spacer(1, 1 * cm))
    story.append(
        Paragraph(
            "Disclaimer: Estimated values are never presented as verified facts. "
            "Missing material quantities are UNKNOWN and must not be read as zero.",
            styles["warn"],
        )
    )
    story.append(PageBreak())

    # Executive summary
    story.append(Paragraph("1. Executive Summary", styles["h1"]))
    indicators = ((payload.get("executive_summary") or {}).get("indicators")) or {}
    ind_rows = [[k, (str(v) if not isinstance(v, dict) else str(v)[:120])] for k, v in indicators.items()]
    if ind_rows:
        story.append(_table(["Indicator", "Value"], ind_rows, [8 * cm, 9 * cm]))
    else:
        story.append(Paragraph("No indicators available.", styles["body"]))
    story.append(Spacer(1, 0.4 * cm))
    for w in payload.get("warnings") or []:
        story.append(Paragraph(f"Warning: {w}", styles["warn"]))
        story.append(Spacer(1, 0.15 * cm))

    # BOM overview
    story.append(Paragraph("2. BOM Overview", styles["h1"]))
    bom = _section_data(payload, "bom")
    if bom is None:
        story.append(Paragraph("BOM section not available — not fabricated.", styles["body"]))
    else:
        story.append(
            Paragraph(
                f"Board: {bom.get('board_name') or '—'} · Status: {bom.get('analysis_status')} · "
                f"Rows: {bom.get('total_rows')} (valid {bom.get('valid_rows')}, invalid {bom.get('invalid_rows')})",
                styles["body"],
            )
        )
        rows = []
        for line in (bom.get("component_inventory") or [])[:200]:
            rows.append(
                [
                    line.get("row_number"),
                    line.get("part_number"),
                    line.get("manufacturer"),
                    line.get("quantity"),
                    line.get("identification_status"),
                    line.get("validation_status"),
                ]
            )
        if rows:
            story.append(
                _table(
                    ["Row", "Part", "Mfr", "Qty", "ID", "Validation"],
                    rows,
                    [1.2 * cm, 4 * cm, 3 * cm, 1.5 * cm, 3.5 * cm, 2.5 * cm],
                )
            )
        if len(bom.get("component_inventory") or []) > 200:
            story.append(Paragraph("Table truncated at 200 rows in PDF; see XLSX for full list.", styles["small"]))

    # Visual
    story.append(Paragraph("3. Visual PCB Analysis", styles["h1"]))
    visual = _section_data(payload, "visual_pcb")
    if visual is None:
        story.append(Paragraph("Visual PCB section not available — not fabricated.", styles["body"]))
    else:
        story.append(
            Paragraph(
                f"Detections: {visual.get('detection_count')} · Visual BOM lines: {visual.get('visual_line_count')} · "
                f"Mode: {visual.get('pcb_mode')}",
                styles["body"],
            )
        )
        story.append(Paragraph(str(visual.get("note") or ""), styles["small"]))
        rows = []
        for d in (visual.get("detections") or [])[:100]:
            rows.append(
                [
                    (d.get("detection_id") or "")[:8],
                    d.get("class"),
                    d.get("detection_confidence"),
                    d.get("identification_status"),
                    (d.get("ocr_normalized") or d.get("ocr_raw") or "")[:24],
                ]
            )
        if rows:
            story.append(
                _table(
                    ["Det ID", "Class", "Conf", "ID status", "OCR"],
                    rows,
                    [2.2 * cm, 3 * cm, 1.8 * cm, 4 * cm, 5 * cm],
                )
            )

    # Material inventory
    story.append(PageBreak())
    story.append(Paragraph("4. Material Inventory", styles["h1"]))
    mat = _section_data(payload, "material_inventory")
    if mat is None:
        story.append(Paragraph("Material inventory not available — not fabricated.", styles["body"]))
    else:
        story.append(Paragraph(str(mat.get("note") or ""), styles["small"]))
        cov = mat.get("coverage") or {}
        if cov:
            story.append(
                Paragraph(
                    "Coverage: "
                    + ", ".join(f"{k}={v}" for k, v in cov.items() if k != "note"),
                    styles["body"],
                )
            )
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
                    "g",
                ]
            )
        if rows:
            story.append(
                _table(
                    ["Material", "Sym", "Status", "Verified g", "Declared g", "Estimated g", "Unit"],
                    rows,
                    [3.5 * cm, 1.2 * cm, 2.4 * cm, 2.2 * cm, 2.2 * cm, 2.2 * cm, 1.2 * cm],
                )
            )

        story.append(Paragraph("5. CRM / SRM / Precious", styles["h1"]))
        class_rows = []
        for label, key in (("CRM", "crm_materials"), ("SRM", "srm_materials"), ("Precious", "precious_materials")):
            for m in mat.get(key) or []:
                class_rows.append(
                    [
                        label,
                        m.get("material_name"),
                        m.get("result_status"),
                        m.get("verified_mass_g"),
                        m.get("estimated_mass_g"),
                        "g",
                    ]
                )
        if class_rows:
            story.append(
                _table(
                    ["Class", "Material", "Status", "Verified g", "Estimated g", "Unit"],
                    class_rows,
                    [2.2 * cm, 4.5 * cm, 2.8 * cm, 2.5 * cm, 2.5 * cm, 1.2 * cm],
                )
            )
        else:
            story.append(Paragraph("No CRM/SRM/precious materials in this run.", styles["body"]))

        unk = mat.get("unknown_or_incomplete") or []
        if unk:
            story.append(Paragraph("Unknown / partially known materials", styles["h1"]))
            story.append(
                _table(
                    ["Material", "Status", "Unknown"],
                    [[u.get("material_name"), u.get("result_status"), u.get("unknown")] for u in unk],
                    [7 * cm, 5 * cm, 3 * cm],
                )
            )

    # Coverage & methodology
    story.append(Paragraph("6. Coverage, Evidence & Methodology", styles["h1"]))
    for w in payload.get("warnings") or []:
        story.append(Paragraph(f"• {w}", styles["warn"]))
    meth = payload.get("methodology") or {}
    story.append(Paragraph(f"Estimation: {meth.get('material_estimation')}", styles["body"]))
    for lim in meth.get("limitations") or []:
        story.append(Paragraph(f"Limitation: {lim}", styles["small"]))
    evidence = _section_data(payload, "evidence_and_sources") or {}
    story.append(Paragraph(str(evidence.get("material_provenance_note") or ""), styles["small"]))

    doc.build(story)
    return buf.getvalue()
