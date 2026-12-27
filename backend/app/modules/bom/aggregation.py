"""Board-level material aggregation from BOM lines × component materials."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.models import (
    BOMLine,
    BOMLineIdentificationStatus,
    BOMLineValidationStatus,
    ClaimVerificationLevel,
    ComponentMaterial,
    ElectronicComponent,
    EstimationStatus,
)
from app.modules.crm_srm.knowledge_interface import MaterialKnowledgeInterface


@dataclass
class MaterialBucket:
    material_id: str | None
    material_name: str
    chemical_symbol: str | None = None
    crm: bool | None = None
    srm: bool | None = None
    precious: bool | None = None
    component_ids: set[str] = field(default_factory=set)
    instance_count: float = 0.0
    declared_by_unit: dict[str, float] = field(default_factory=dict)
    estimated_by_unit: dict[str, float] = field(default_factory=dict)
    unknown_reasons: set[str] = field(default_factory=set)
    sources: set[str] = field(default_factory=set)
    verification_levels: set[str] = field(default_factory=set)
    evidence_types: set[str] = field(default_factory=set)
    line_ids: list[str] = field(default_factory=list)


def _is_declared(row: ComponentMaterial) -> bool:
    if row.estimation_status == EstimationStatus.estimated:
        return False
    return row.confidence in {
        ClaimVerificationLevel.verified,
        ClaimVerificationLevel.partially_verified,
    }


def aggregate_materials(db: Session, lines: list[BOMLine]) -> dict[str, Any]:
    kb = MaterialKnowledgeInterface(db)
    buckets: dict[str, MaterialBucket] = {}

    component_ids = {line.component_id for line in lines if line.component_id}
    components: dict[UUID, ElectronicComponent] = {}
    if component_ids:
        rows = db.scalars(
            select(ElectronicComponent)
            .where(ElectronicComponent.id.in_(component_ids))
            .options(joinedload(ElectronicComponent.materials))
        ).unique().all()
        components = {c.id: c for c in rows}

    for line in lines:
        if line.validation_status == BOMLineValidationStatus.invalid:
            continue
        if line.identification_status not in {
            BOMLineIdentificationStatus.identified,
            BOMLineIdentificationStatus.partially_identified,
        }:
            continue
        if line.component_id is None:
            continue
        component = components.get(line.component_id)
        if component is None:
            continue
        qty = line.quantity_value if line.quantity_value is not None else 0.0
        if qty <= 0:
            continue

        materials = component.materials or []
        if not materials:
            # Presence of component without composition — skip aggregation entry
            continue

        for mat in materials:
            key = str(mat.material_id) if mat.material_id else f"unresolved:{mat.original_material_name}"
            bucket = buckets.get(key)
            if bucket is None:
                symbol = None
                crm = srm = precious = None
                name = mat.original_material_name
                if mat.material_id:
                    meta = kb.get_metadata(mat.material_id)
                    cls = kb.get_regulatory_classification(mat.material_id)
                    if meta:
                        name = meta["standardized_name"]
                        symbol = meta.get("chemical_symbol")
                    crm, srm, precious = cls["crm"], cls["srm"], cls["precious"]
                bucket = MaterialBucket(
                    material_id=str(mat.material_id) if mat.material_id else None,
                    material_name=name,
                    chemical_symbol=symbol,
                    crm=crm,
                    srm=srm,
                    precious=precious,
                )
                buckets[key] = bucket

            bucket.component_ids.add(str(component.id))
            bucket.instance_count += qty
            bucket.line_ids.append(str(line.id))
            bucket.evidence_types.add(mat.evidence_type.value)
            bucket.verification_levels.add(mat.confidence.value)
            if mat.mapping_notes:
                bucket.sources.add(mat.mapping_notes)
            bucket.sources.add(mat.evidence_type.value)

            unit = (mat.unit or "").strip() or None
            mass_raw = mat.mass_value
            if mass_raw is not None and str(mass_raw).strip() and unit:
                try:
                    per_unit = float(str(mass_raw).replace(",", ""))
                    total = per_unit * qty
                    target = bucket.declared_by_unit if _is_declared(mat) else bucket.estimated_by_unit
                    target[unit] = target.get(unit, 0.0) + total
                except ValueError:
                    bucket.unknown_reasons.add(
                        f"Non-numeric mass_value for {mat.original_material_name}"
                    )
            elif mat.mass_fraction:
                bucket.unknown_reasons.add(
                    "Mass fraction present without absolute component mass; "
                    "absolute board mass cannot be calculated without inventing weight."
                )
            else:
                bucket.unknown_reasons.add(
                    f"No mass_value/unit for {mat.original_material_name}; presence only."
                )

    materials_out = []
    for bucket in sorted(buckets.values(), key=lambda b: b.material_name.lower()):
        declared = _unit_payload(bucket.declared_by_unit)
        estimated = _unit_payload(bucket.estimated_by_unit)
        unknown = bool(bucket.unknown_reasons) or (not declared["values"] and not estimated["values"])
        materials_out.append(
            {
                "material_id": bucket.material_id,
                "material_name": bucket.material_name,
                "chemical_symbol": bucket.chemical_symbol,
                "crm": bucket.crm,
                "srm": bucket.srm,
                "precious": bucket.precious,
                "component_type_count": len(bucket.component_ids),
                "total_component_instances": bucket.instance_count,
                "declared_mass": declared,
                "estimated_mass": estimated,
                "unknown_quantity": unknown,
                "unknown_reasons": sorted(bucket.unknown_reasons),
                "sources": sorted(bucket.sources),
                "verification_status": sorted(bucket.verification_levels),
                "evidence_types": sorted(bucket.evidence_types),
                "bom_line_ids": bucket.line_ids,
                "component_ids": sorted(bucket.component_ids),
            }
        )

    return {
        "materials": materials_out,
        "unique_materials": len(materials_out),
        "crm_materials": sum(1 for m in materials_out if m["crm"]),
        "srm_materials": sum(1 for m in materials_out if m["srm"]),
        "precious_materials": sum(1 for m in materials_out if m["precious"]),
        "materials_with_declared_mass": sum(
            1 for m in materials_out if m["declared_mass"]["values"]
        ),
        "materials_with_estimated_mass": sum(
            1 for m in materials_out if m["estimated_mass"]["values"]
        ),
        "materials_with_unknown_quantity": sum(1 for m in materials_out if m["unknown_quantity"]),
    }


def _unit_payload(by_unit: dict[str, float]) -> dict[str, Any]:
    # Never merge incompatible units into a single number
    return {
        "values": [{"unit": unit, "total": round(total, 8)} for unit, total in sorted(by_unit.items())],
        "note": "Totals are per unit; incompatible units are never summed together.",
    }
