"""Stable report payloads for future Excel reporting (Phase 3 prep — not full Excel yet)."""

from __future__ import annotations

from typing import Any

from app.db.models import BOMAnalysis, BOMLine


def build_report_payload(
    analysis: BOMAnalysis,
    lines: list[BOMLine],
    *,
    summary: dict[str, Any],
    materials: dict[str, Any],
) -> dict[str, Any]:
    unresolved = [
        {
            "line_id": str(line.id),
            "row_number": line.row_number,
            "part_number": line.original_part_number,
            "manufacturer": line.manufacturer,
            "identification_status": line.identification_status.value,
            "validation_status": line.validation_status.value,
            "error_message": line.error_message,
            "candidate_ids": line.candidate_ids or [],
        }
        for line in lines
        if line.identification_status.value
        in {"AMBIGUOUS", "NOT_FOUND", "INVALID", "PENDING", "PARTIALLY_IDENTIFIED"}
        or line.validation_status.value == "invalid"
    ]
    inventory = [
        {
            "line_id": str(line.id),
            "row_number": line.row_number,
            "part_number": line.original_part_number,
            "normalized_part_number": line.normalized_part_number,
            "manufacturer": line.manufacturer,
            "description": line.description,
            "quantity": line.quantity_value,
            "reference_designators": line.reference_designators,
            "component_id": str(line.component_id) if line.component_id else None,
            "identification_status": line.identification_status.value,
            "validation_status": line.validation_status.value,
        }
        for line in lines
    ]
    return {
        "schema_version": "recyclai-bom-report-v1",
        "methodology": {
            "identification": "Phase 2 ComponentIdentificationService (local DB + providers)",
            "material_mapping": "Phase 1B MaterialKnowledgeInterface",
            "aggregation": (
                "quantity × absolute mass_value per unit; fractions without component mass "
                "are presence-only (unknown absolute mass). Declared and estimated kept separate."
            ),
            "synthetic_fixtures": "Synthetic catalog materials are labelled; not scientific validation.",
        },
        "summary": summary,
        "component_inventory": inventory,
        "material_inventory": materials.get("materials", []),
        "material_totals": {
            "unique_materials": materials.get("unique_materials", 0),
            "crm_materials": materials.get("crm_materials", 0),
            "srm_materials": materials.get("srm_materials", 0),
            "precious_materials": materials.get("precious_materials", 0),
        },
        "sources": _collect_sources(materials),
        "unresolved_components": unresolved,
        "board_id": str(analysis.board_id),
        "analysis_id": str(analysis.id),
        "analysis_status": analysis.analysis_status.value,
    }


def _collect_sources(materials: dict[str, Any]) -> list[str]:
    sources: set[str] = set()
    for row in materials.get("materials", []):
        for src in row.get("sources") or []:
            sources.add(src)
    return sorted(sources)
