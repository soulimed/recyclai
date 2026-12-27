"""Stable versioned report schema — recyclai-report-v1."""

from __future__ import annotations

from typing import Any

SCHEMA_VERSION = "recyclai-report-v1"

METHODOLOGY_BLOCK = {
    "schema_version": SCHEMA_VERSION,
    "identification": "Phase 2 ComponentIdentificationService",
    "material_mapping": "Phase 1B MaterialKnowledgeInterface",
    "material_estimation": "Phase 5 recyclai-estimation-v1 (qty × mass_g × fraction)",
    "vision": "Phase 4A/4B PCB vision + Visual BOM (detection counts ≠ stock mass)",
    "limitations": [
        "Missing material quantities are UNKNOWN, never zero",
        "Verified and estimated masses are never mixed in a single total",
        "No component mass inferred from PCB images",
        "Synthetic fixtures are labelled and are not scientific validation",
        "Empty sections mean data was unavailable, not fabricated",
    ],
}


def empty_section(reason: str) -> dict[str, Any]:
    return {"available": False, "reason": reason, "data": None}


def available_section(data: Any) -> dict[str, Any]:
    return {"available": True, "reason": None, "data": data}


def wrap_report(
    *,
    report_type: str,
    title: str,
    generated_at: str,
    source_ids: dict[str, str | None],
    sections: dict[str, Any],
    warnings: list[str],
    executive_summary: dict[str, Any],
) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "report_type": report_type,
        "title": title,
        "generated_at": generated_at,
        "source_ids": source_ids,
        "executive_summary": executive_summary,
        "sections": sections,
        "warnings": warnings,
        "methodology": METHODOLOGY_BLOCK,
        "reproducibility": {
            "note": "Same stored analysis IDs + schema_version yield equivalent payloads",
            "schema_version": SCHEMA_VERSION,
        },
    }
