"""Evidence reference builders — never invent citations."""

from __future__ import annotations

from typing import Any
from uuid import UUID


def evidence_ref(
    *,
    source_type: str,
    source_id: str | None,
    related_component_id: str | None = None,
    related_material_id: str | None = None,
    verification_status: str | None = None,
    statement: str,
    route: str | None = None,
    value: Any = None,
) -> dict[str, Any]:
    return {
        "source_type": source_type,
        "source_id": source_id,
        "related_component_id": related_component_id,
        "related_material_id": related_material_id,
        "verification_status": verification_status,
        "statement": statement,
        "value": value,
        "route": route,
    }


def from_material_kb(material_id: UUID | str, meta: dict, classification: dict, sources: list) -> list[dict]:
    mid = str(material_id)
    refs = [
        evidence_ref(
            source_type="REGULATORY_CLASSIFICATION",
            source_id=mid,
            related_material_id=mid,
            verification_status="SOURCE_DECLARED",
            statement=f"{meta.get('standardized_name')} CRM={classification.get('crm')} "
            f"SRM={classification.get('srm')} precious={classification.get('precious')}",
            route=f"/knowledge/{mid}",
            value=classification,
        )
    ]
    for src in sources or []:
        refs.append(
            evidence_ref(
                source_type="REGULATORY_SOURCE",
                source_id=src.get("id"),
                related_material_id=mid,
                verification_status=src.get("verification_status"),
                statement=f"{src.get('title')} ({src.get('publisher')})",
                route=f"/knowledge/{mid}",
                value=src.get("source_url"),
            )
        )
    return refs


def from_estimation_result(result: dict) -> list[dict]:
    refs = []
    provenance = result.get("provenance") or {}
    lines = provenance.get("lines") or []
    for line in lines:
        refs.append(
            evidence_ref(
                source_type="ESTIMATION_CALCULATION",
                source_id=line.get("composition_evidence_id") or line.get("component_mass_evidence_id"),
                related_component_id=line.get("component_id"),
                related_material_id=result.get("material_id"),
                verification_status=result.get("result_status"),
                statement=line.get("methodology")
                or provenance.get("formula")
                or "Stored Phase 5 estimation provenance",
                route="/materials",
                value={
                    "verified_mass_g": result.get("verified_mass_g"),
                    "declared_mass_g": result.get("declared_mass_g"),
                    "estimated_mass_g": result.get("estimated_mass_g"),
                    "unknown": result.get("unknown"),
                },
            )
        )
    if not refs:
        refs.append(
            evidence_ref(
                source_type="ESTIMATION_CALCULATION",
                source_id=result.get("result_id") or result.get("id"),
                related_material_id=result.get("material_id"),
                verification_status=result.get("result_status"),
                statement="Estimation result row (no line-level provenance attached)",
                route="/materials",
                value=result.get("result_status"),
            )
        )
    return refs
