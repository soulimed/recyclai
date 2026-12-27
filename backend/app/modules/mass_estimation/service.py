"""Phase 5 material estimation orchestrator."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.models import (
    BOMAnalysis,
    BOMLine,
    BOMLineIdentificationStatus,
    BOMLineValidationStatus,
    ComponentMassEvidence,
    ElectronicComponent,
    MaterialCompositionEvidence,
    MaterialEstimationResult,
    MaterialEstimationRun,
    VisualBOM,
    VisualBOMLine,
)
from app.modules.crm_srm.knowledge_interface import MaterialKnowledgeInterface
from app.modules.mass_estimation.validation import (
    DECLARED_STATUSES,
    ESTIMATED_STATUSES,
    VERIFIED_STATUSES,
    validate_composition_input,
    validate_mass_input,
)

METHODOLOGY = "recyclai-estimation-v1"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _status_bucket(verification_status: str) -> str:
    u = verification_status.upper()
    if u in VERIFIED_STATUSES or u == "VERIFIED":
        return "verified"
    if u in ESTIMATED_STATUSES or "ESTIMAT" in u:
        return "estimated"
    if u in DECLARED_STATUSES or "DECLARE" in u or u == "SOURCE_DECLARED":
        return "declared"
    return "declared"


class MaterialEstimationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.kb = MaterialKnowledgeInterface(db)

    # --- mass evidence ---

    def add_component_mass(
        self,
        component_id: UUID,
        *,
        original_value: str,
        original_unit: str,
        source_type: str,
        verification_status: str,
        source_reference: str | None = None,
        extraction_method: str | None = None,
        uncertainty_notes: str | None = None,
        provenance: dict | None = None,
        activate: bool = True,
    ) -> ComponentMassEvidence:
        if self.db.get(ElectronicComponent, component_id) is None:
            raise ValueError("Component not found")
        result = validate_mass_input(original_value, original_unit)
        result.raise_if_invalid()
        if activate:
            for row in self.db.scalars(
                select(ComponentMassEvidence).where(
                    ComponentMassEvidence.component_id == component_id,
                    ComponentMassEvidence.is_active.is_(True),
                )
            ).all():
                row.is_active = False
        evidence = ComponentMassEvidence(
            id=uuid.uuid4(),
            component_id=component_id,
            original_value=str(original_value),
            original_unit=original_unit,
            normalized_value_g=result.normalized.get("normalized_value_g"),
            source_type=source_type,
            source_reference=source_reference,
            verification_status=verification_status.upper(),
            extraction_method=extraction_method,
            uncertainty_notes=uncertainty_notes,
            is_active=True,
            provenance=provenance or {"recorded_at": _now()},
        )
        self.db.add(evidence)
        self.db.commit()
        return evidence

    def list_component_mass(self, component_id: UUID) -> list[ComponentMassEvidence]:
        return list(
            self.db.scalars(
                select(ComponentMassEvidence)
                .where(ComponentMassEvidence.component_id == component_id)
                .order_by(ComponentMassEvidence.created_at.desc())
            ).all()
        )

    def active_mass(self, component_id: UUID) -> ComponentMassEvidence | None:
        return self.db.scalar(
            select(ComponentMassEvidence).where(
                ComponentMassEvidence.component_id == component_id,
                ComponentMassEvidence.is_active.is_(True),
            )
        )

    # --- composition evidence ---

    def add_composition_evidence(
        self,
        component_id: UUID,
        *,
        original_material_name: str,
        composition_kind: str,
        source_type: str,
        verification_status: str,
        original_value: str | None = None,
        original_unit: str | None = None,
        material_id: UUID | None = None,
        component_material_id: UUID | None = None,
        source_reference: str | None = None,
        extraction_method: str | None = None,
        provenance: dict | None = None,
    ) -> MaterialCompositionEvidence:
        if self.db.get(ElectronicComponent, component_id) is None:
            raise ValueError("Component not found")
        result = validate_composition_input(
            composition_kind=composition_kind,
            original_value=original_value,
            original_unit=original_unit,
        )
        result.raise_if_invalid()
        # Optional KB mapping if material_id not provided
        if material_id is None:
            matches = self.kb.lookup(original_material_name)
            exact = [m for m in matches if m["score"] >= 1.0]
            if len(exact) == 1:
                material_id = UUID(exact[0]["material_id"])
            elif len(matches) == 1 and matches[0]["score"] >= 0.7:
                material_id = UUID(matches[0]["material_id"])

        evidence = MaterialCompositionEvidence(
            id=uuid.uuid4(),
            component_id=component_id,
            material_id=material_id,
            component_material_id=component_material_id,
            original_material_name=original_material_name,
            composition_kind=composition_kind.lower(),
            original_value=original_value,
            original_unit=original_unit,
            normalized_fraction=result.normalized.get("normalized_fraction"),
            range_low_fraction=result.normalized.get("range_low_fraction"),
            range_high_fraction=result.normalized.get("range_high_fraction"),
            absolute_mass_g=result.normalized.get("absolute_mass_g"),
            source_type=source_type,
            source_reference=source_reference,
            verification_status=verification_status.upper(),
            extraction_method=extraction_method,
            is_active=True,
            provenance=provenance or {"recorded_at": _now()},
        )
        self.db.add(evidence)
        self.db.commit()
        return evidence

    def list_composition(self, component_id: UUID) -> list[MaterialCompositionEvidence]:
        return list(
            self.db.scalars(
                select(MaterialCompositionEvidence)
                .where(
                    MaterialCompositionEvidence.component_id == component_id,
                    MaterialCompositionEvidence.is_active.is_(True),
                )
                .order_by(MaterialCompositionEvidence.created_at.desc())
            ).all()
        )

    def component_evidence_bundle(self, component_id: UUID) -> dict[str, Any]:
        return {
            "component_id": str(component_id),
            "mass": [
                {
                    "id": str(m.id),
                    "original_value": m.original_value,
                    "original_unit": m.original_unit,
                    "normalized_value_g": m.normalized_value_g,
                    "source_type": m.source_type,
                    "verification_status": m.verification_status,
                    "is_active": m.is_active,
                    "source_reference": m.source_reference,
                }
                for m in self.list_component_mass(component_id)
            ],
            "composition": [
                {
                    "id": str(c.id),
                    "material_name": c.original_material_name,
                    "material_id": str(c.material_id) if c.material_id else None,
                    "kind": c.composition_kind,
                    "original_value": c.original_value,
                    "normalized_fraction": c.normalized_fraction,
                    "absolute_mass_g": c.absolute_mass_g,
                    "verification_status": c.verification_status,
                    "source_type": c.source_type,
                }
                for c in self.list_composition(component_id)
            ],
        }

    def _import_phase2_composition(self, component: ElectronicComponent) -> list[MaterialCompositionEvidence]:
        """Use existing ComponentMaterial rows as composition evidence when no Phase 5 rows exist."""
        existing = self.list_composition(component.id)
        if existing:
            return existing
        imported: list[MaterialCompositionEvidence] = []
        for mat in component.materials or []:
            kind = "unknown"
            value = None
            unit = mat.unit
            if mat.mass_value and mat.unit:
                kind = "absolute_mass"
                value = str(mat.mass_value)
            elif mat.mass_fraction:
                kind = "mass_fraction"
                value = str(mat.mass_fraction)
                unit = unit or "fraction"
            else:
                kind = "presence_only"
            # Never promote unverified/estimated Phase 2 rows to VERIFIED
            if mat.verification_status and mat.verification_status.value == "verified":
                vstatus = "VERIFIED"
            elif (
                (mat.estimation_status and mat.estimation_status.value == "estimated")
                or (mat.confidence and mat.confidence.value == "ESTIMATED")
            ):
                vstatus = "ESTIMATED"
            elif mat.confidence and mat.confidence.value == "VERIFIED":
                vstatus = "SOURCE_DECLARED"
            else:
                vstatus = "SOURCE_DECLARED"
            try:
                row = self.add_composition_evidence(
                    component.id,
                    original_material_name=mat.original_material_name,
                    composition_kind=kind,
                    source_type=mat.evidence_type.value if mat.evidence_type else "COMPONENT_MATERIAL",
                    verification_status=vstatus,
                    original_value=value,
                    original_unit=unit,
                    material_id=mat.material_id,
                    component_material_id=mat.id,
                    source_reference=mat.mapping_notes,
                    extraction_method="imported_from_phase2_component_material",
                    provenance={
                        "imported": True,
                        "estimation_status": mat.estimation_status.value if mat.estimation_status else None,
                        "phase2_verification": mat.verification_status.value if mat.verification_status else None,
                    },
                )
                imported.append(row)
            except ValueError:
                # Keep presence/unknown without failing the run
                row = MaterialCompositionEvidence(
                    id=uuid.uuid4(),
                    component_id=component.id,
                    material_id=mat.material_id,
                    component_material_id=mat.id,
                    original_material_name=mat.original_material_name,
                    composition_kind="presence_only",
                    source_type="COMPONENT_MATERIAL",
                    verification_status="UNVERIFIED",
                    is_active=True,
                    provenance={"import_fallback": True},
                )
                self.db.add(row)
                imported.append(row)
        if imported:
            self.db.commit()
        return imported

    def _lines_from_bom(self, bom_analysis_id: UUID) -> list[dict[str, Any]]:
        bom = self.db.scalar(
            select(BOMAnalysis)
            .where(BOMAnalysis.id == bom_analysis_id)
            .options(joinedload(BOMAnalysis.lines))
        )
        if bom is None:
            raise ValueError("BOM analysis not found")
        lines = []
        for line in bom.lines:
            if line.validation_status == BOMLineValidationStatus.invalid:
                continue
            if line.identification_status not in {
                BOMLineIdentificationStatus.identified,
                BOMLineIdentificationStatus.partially_identified,
            }:
                continue
            if not line.component_id or not line.quantity_value or line.quantity_value <= 0:
                continue
            lines.append(
                {
                    "bom_line_id": str(line.id),
                    "component_id": line.component_id,
                    "quantity": float(line.quantity_value),
                    "source": "bom_analysis",
                }
            )
        return lines

    def _lines_from_visual(self, visual_bom_id: UUID) -> list[dict[str, Any]]:
        visual = self.db.scalar(
            select(VisualBOM)
            .where(VisualBOM.id == visual_bom_id)
            .options(joinedload(VisualBOM.lines))
        )
        if visual is None:
            raise ValueError("Visual BOM not found")
        # Prefer transferred BOM if present
        if visual.bom_analysis_id:
            return self._lines_from_bom(visual.bom_analysis_id)
        grouped: dict[UUID, float] = defaultdict(float)
        meta: dict[UUID, list[str]] = defaultdict(list)
        for line in visual.lines:
            # Phase 8H: require human-verified Visual BOM lines (not OCR auto-match)
            if (
                line.identification_status != "IDENTIFIED"
                or not line.component_id
                or line.review_status != "human_reviewed"
            ):
                continue
            grouped[line.component_id] += 1.0  # each detection counts once
            meta[line.component_id].append(str(line.detection_id))
        return [
            {
                "bom_line_id": None,
                "component_id": cid,
                "quantity": qty,
                "source": "visual_bom",
                "detection_ids": meta[cid],
            }
            for cid, qty in grouped.items()
        ]

    def run_estimation(
        self,
        *,
        bom_analysis_id: UUID | None = None,
        visual_bom_id: UUID | None = None,
        import_phase2_composition: bool = True,
    ) -> MaterialEstimationRun:
        if not bom_analysis_id and not visual_bom_id:
            raise ValueError("Provide bom_analysis_id or visual_bom_id")
        if bom_analysis_id:
            line_specs = self._lines_from_bom(bom_analysis_id)
        else:
            assert visual_bom_id is not None
            line_specs = self._lines_from_visual(visual_bom_id)

        validation_issues: list[dict[str, Any]] = []
        contributions: list[dict[str, Any]] = []

        # Coverage counters
        total_qty = sum(s["quantity"] for s in line_specs)
        identified_qty = total_qty
        qty_with_mass = 0.0
        qty_with_composition = 0.0
        qty_with_both = 0.0
        qty_partial = 0.0
        qty_unknown_composition = 0.0

        component_ids = {s["component_id"] for s in line_specs}
        components = {
            c.id: c
            for c in self.db.scalars(
                select(ElectronicComponent)
                .where(ElectronicComponent.id.in_(component_ids))
                .options(joinedload(ElectronicComponent.materials))
            ).unique().all()
        } if component_ids else {}

        for spec in line_specs:
            component = components.get(spec["component_id"])
            if component is None:
                validation_issues.append({"code": "missing_component", "component_id": str(spec["component_id"])})
                continue
            qty = spec["quantity"]
            mass = self.active_mass(component.id)
            comps = self.list_composition(component.id)
            if import_phase2_composition and not comps:
                comps = self._import_phase2_composition(component)

            has_mass = mass is not None and mass.normalized_value_g is not None
            usable_comps = [
                c
                for c in comps
                if c.composition_kind not in {"unknown"}
                and (
                    c.normalized_fraction is not None
                    or c.absolute_mass_g is not None
                    or c.range_low_fraction is not None
                    or c.composition_kind == "presence_only"
                )
            ]
            has_comp = len(usable_comps) > 0
            if has_mass:
                qty_with_mass += qty
            if has_comp:
                qty_with_composition += qty
            if has_mass and has_comp:
                qty_with_both += qty

            if not has_comp:
                qty_unknown_composition += qty
                contributions.append(
                    {
                        "material_key": f"unknown_composition:{component.id}",
                        "material_name": f"UNKNOWN composition ({component.part_number})",
                        "material_id": None,
                        "status": "UNKNOWN",
                        "qty": qty,
                        "unknown": True,
                        "provenance": {
                            "bom_line_id": spec.get("bom_line_id"),
                            "component_id": str(component.id),
                            "quantity": qty,
                            "reason": "No material composition evidence",
                            "mass_g": mass.normalized_value_g if mass else None,
                        },
                    }
                )
                continue

            # Detect partial: presence-only or missing fraction for some rows
            calculable = [
                c
                for c in usable_comps
                if c.normalized_fraction is not None
                or c.absolute_mass_g is not None
                or (c.range_low_fraction is not None and c.range_high_fraction is not None)
            ]
            if len(calculable) < len(usable_comps):
                qty_partial += qty

            if not has_mass and not any(c.absolute_mass_g is not None for c in calculable):
                for c in usable_comps:
                    contributions.append(
                        {
                            "material_key": str(c.material_id) if c.material_id else f"name:{c.original_material_name}",
                            "material_name": c.original_material_name,
                            "material_id": c.material_id,
                            "status": "PARTIALLY_KNOWN" if c.normalized_fraction is not None else "UNKNOWN",
                            "qty": qty,
                            "unknown": True,
                            "presence_only": c.composition_kind == "presence_only",
                            "provenance": {
                                "bom_line_id": spec.get("bom_line_id"),
                                "component_id": str(component.id),
                                "quantity": qty,
                                "composition_evidence_id": str(c.id),
                                "reason": "Component mass UNKNOWN; cannot compute absolute material mass from fraction",
                                "fraction": c.normalized_fraction,
                                "mass_source": None,
                            },
                        }
                    )
                continue

            mass_g = mass.normalized_value_g if mass else None
            mass_bucket = _status_bucket(mass.verification_status) if mass else "estimated"

            for c in calculable:
                # Prefer absolute mass per component instance when provided
                if c.absolute_mass_g is not None:
                    per_instance = c.absolute_mass_g
                    low = high = None
                    method = "qty * absolute_material_mass_g"
                elif c.range_low_fraction is not None and c.range_high_fraction is not None and mass_g is not None:
                    per_instance = None
                    low = mass_g * c.range_low_fraction
                    high = mass_g * c.range_high_fraction
                    method = "qty * component_mass_g * [fraction_low, fraction_high]"
                elif c.normalized_fraction is not None and mass_g is not None:
                    per_instance = mass_g * c.normalized_fraction
                    low = high = None
                    method = "qty * component_mass_g * mass_fraction"
                else:
                    continue

                comp_bucket = _status_bucket(c.verification_status)
                if mass_bucket == "estimated" or comp_bucket == "estimated":
                    result_status = "ESTIMATED"
                elif mass_bucket == "verified" and comp_bucket == "verified":
                    result_status = "VERIFIED"
                elif mass_bucket in {"verified", "declared"} and comp_bucket in {"verified", "declared"}:
                    result_status = "SOURCE_DECLARED"
                else:
                    result_status = "PARTIALLY_KNOWN"

                total = (per_instance * qty) if per_instance is not None else None
                contributions.append(
                    {
                        "material_key": str(c.material_id) if c.material_id else f"name:{c.original_material_name}",
                        "material_name": c.original_material_name,
                        "material_id": c.material_id,
                        "status": result_status,
                        "qty": qty,
                        "verified_g": total if result_status == "VERIFIED" else None,
                        "declared_g": total if result_status == "SOURCE_DECLARED" else None,
                        "estimated_g": total if result_status == "ESTIMATED" else None,
                        "partial_g": total if result_status == "PARTIALLY_KNOWN" else None,
                        "range_low_g": (low * qty) if low is not None else None,
                        "range_high_g": (high * qty) if high is not None else None,
                        "unknown": False,
                        "provenance": {
                            "bom_line_id": spec.get("bom_line_id"),
                            "component_id": str(component.id),
                            "part_number": component.part_number,
                            "quantity": qty,
                            "component_mass_g": mass_g,
                            "component_mass_evidence_id": str(mass.id) if mass else None,
                            "component_mass_verification": mass.verification_status if mass else None,
                            "composition_evidence_id": str(c.id),
                            "composition_verification": c.verification_status,
                            "fraction": c.normalized_fraction,
                            "absolute_mass_g": c.absolute_mass_g,
                            "methodology": method,
                            "methodology_version": METHODOLOGY,
                            "note": "Estimated inputs keep ESTIMATED status; missing mass never treated as zero",
                        },
                    }
                )

        # Aggregate by material (avoid double-counting same contribution keys carefully)
        buckets: dict[str, dict[str, Any]] = {}
        for contrib in contributions:
            key = contrib["material_key"]
            b = buckets.get(key)
            if b is None:
                name = contrib["material_name"]
                symbol = crm = srm = precious = None
                mid = contrib.get("material_id")
                if mid:
                    meta = self.kb.get_metadata(mid)
                    cls = self.kb.get_regulatory_classification(mid)
                    if meta:
                        name = meta["standardized_name"]
                        symbol = meta.get("chemical_symbol")
                    crm, srm, precious = cls["crm"], cls["srm"], cls["precious"]
                b = {
                    "material_id": mid,
                    "material_name": name,
                    "chemical_symbol": symbol,
                    "crm": crm,
                    "srm": srm,
                    "precious": precious,
                    "verified_mass_g": 0.0,
                    "declared_mass_g": 0.0,
                    "estimated_mass_g": 0.0,
                    "range_low_g": 0.0,
                    "range_high_g": 0.0,
                    "has_range": False,
                    "unknown": False,
                    "statuses": set(),
                    "instance_count": 0.0,
                    "line_provenance": [],
                }
                buckets[key] = b
            b["instance_count"] += contrib["qty"]
            b["statuses"].add(contrib["status"])
            b["line_provenance"].append(contrib["provenance"])
            if contrib.get("unknown"):
                b["unknown"] = True
            if contrib.get("verified_g"):
                b["verified_mass_g"] += contrib["verified_g"]
            if contrib.get("declared_g"):
                b["declared_mass_g"] += contrib["declared_g"]
            if contrib.get("estimated_g"):
                b["estimated_mass_g"] += contrib["estimated_g"]
            if contrib.get("partial_g"):
                # keep under declared/partial via status PARTIALLY_KNOWN — store in estimated? No — use declared bucket note
                b["declared_mass_g"] += contrib["partial_g"]
            if contrib.get("range_low_g") is not None:
                b["has_range"] = True
                b["range_low_g"] += contrib["range_low_g"]
                b["range_high_g"] += contrib["range_high_g"] or 0.0

        run = MaterialEstimationRun(
            id=uuid.uuid4(),
            bom_analysis_id=bom_analysis_id,
            visual_bom_id=visual_bom_id,
            status="completed",
            methodology_version=METHODOLOGY,
            validation_report={"issues": validation_issues},
            completed_at=_now(),
        )
        self.db.add(run)
        self.db.flush()

        results_out = []
        for b in buckets.values():
            statuses = b["statuses"]
            if b["unknown"] and not (b["verified_mass_g"] or b["declared_mass_g"] or b["estimated_mass_g"] or b["has_range"]):
                result_status = "UNKNOWN"
            elif "REQUIRES_REVIEW" in statuses:
                result_status = "REQUIRES_REVIEW"
            elif statuses == {"VERIFIED"}:
                result_status = "VERIFIED"
            elif "ESTIMATED" in statuses and not ({"VERIFIED"} & statuses):
                result_status = "ESTIMATED"
            elif "PARTIALLY_KNOWN" in statuses or b["unknown"]:
                result_status = "PARTIALLY_KNOWN"
            else:
                result_status = "SOURCE_DECLARED"

            row = MaterialEstimationResult(
                id=uuid.uuid4(),
                run_id=run.id,
                material_id=b["material_id"],
                material_name=b["material_name"],
                chemical_symbol=b["chemical_symbol"],
                crm=b["crm"],
                srm=b["srm"],
                precious=b["precious"],
                result_status=result_status,
                verified_mass_g=b["verified_mass_g"] or None,
                declared_mass_g=b["declared_mass_g"] or None,
                estimated_mass_g=b["estimated_mass_g"] or None,
                range_low_g=b["range_low_g"] if b["has_range"] else None,
                range_high_g=b["range_high_g"] if b["has_range"] else None,
                unknown=b["unknown"] and result_status in {"UNKNOWN", "PARTIALLY_KNOWN"},
                component_instance_count=b["instance_count"],
                provenance={
                    "lines": b["line_provenance"],
                    "methodology_version": METHODOLOGY,
                    "formula": "Material mass = quantity × component_mass_g × fraction (or qty × absolute material mass)",
                },
            )
            self.db.add(row)
            results_out.append(row)

        coverage = {
            "total_component_quantity": total_qty,
            "identified_component_quantity": identified_qty,
            "components_with_known_mass_qty": qty_with_mass,
            "components_with_known_composition_qty": qty_with_composition,
            "components_with_mass_and_composition_qty": qty_with_both,
            "components_with_partial_composition_qty": qty_partial,
            "components_with_unknown_composition_qty": qty_unknown_composition,
            "note": "Missing mass/composition is UNKNOWN, never zero",
        }
        summary = {
            "unique_materials": len(results_out),
            "crm_materials": sum(1 for r in results_out if r.crm),
            "srm_materials": sum(1 for r in results_out if r.srm),
            "precious_materials": sum(1 for r in results_out if r.precious),
            "verified_quantity_rows": sum(1 for r in results_out if r.verified_mass_g),
            "estimated_quantity_rows": sum(1 for r in results_out if r.estimated_mass_g),
            "unknown_rows": sum(1 for r in results_out if r.unknown or r.result_status == "UNKNOWN"),
        }
        run.coverage = coverage
        run.summary = summary
        run.report_payload = self._build_report(run, results_out, coverage, summary)
        self.db.commit()
        return self.get_run(run.id)  # type: ignore[return-value]

    def _build_report(
        self,
        run: MaterialEstimationRun,
        results: list[MaterialEstimationResult],
        coverage: dict,
        summary: dict,
    ) -> dict[str, Any]:
        return {
            "schema_version": "recyclai-material-inventory-v1",
            "methodology": {
                "version": METHODOLOGY,
                "formula": "qty × component_mass_g × mass_fraction (or qty × absolute material mass_g)",
                "limitations": [
                    "No mass inferred from PCB images",
                    "Missing values are UNKNOWN, not zero",
                    "Estimated inputs keep ESTIMATED results",
                    "Verified and estimated quantities stored separately",
                ],
            },
            "analysis_metadata": {
                "run_id": str(run.id),
                "bom_analysis_id": str(run.bom_analysis_id) if run.bom_analysis_id else None,
                "visual_bom_id": str(run.visual_bom_id) if run.visual_bom_id else None,
                "completed_at": run.completed_at,
            },
            "coverage": coverage,
            "summary": summary,
            "material_inventory": [
                {
                    "material_id": str(r.material_id) if r.material_id else None,
                    "name": r.material_name,
                    "symbol": r.chemical_symbol,
                    "crm": r.crm,
                    "srm": r.srm,
                    "precious": r.precious,
                    "status": r.result_status,
                    "verified_mass_g": r.verified_mass_g,
                    "declared_mass_g": r.declared_mass_g,
                    "estimated_mass_g": r.estimated_mass_g,
                    "range_g": [r.range_low_g, r.range_high_g] if r.range_low_g is not None else None,
                    "unknown": r.unknown,
                    "provenance": r.provenance,
                }
                for r in results
            ],
            "evidence_references": "See each result.provenance.lines[*] for mass and composition evidence IDs",
        }

    def get_run(self, run_id: UUID) -> MaterialEstimationRun | None:
        return self.db.scalars(
            select(MaterialEstimationRun)
            .where(MaterialEstimationRun.id == run_id)
            .options(joinedload(MaterialEstimationRun.results))
        ).unique().first()

    def list_runs(
        self,
        *,
        bom_analysis_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[MaterialEstimationRun], int]:
        stmt = select(MaterialEstimationRun).order_by(MaterialEstimationRun.created_at.desc())
        if bom_analysis_id:
            stmt = stmt.where(MaterialEstimationRun.bom_analysis_id == bom_analysis_id)
        rows = list(self.db.scalars(stmt).all())
        return rows[offset : offset + limit], len(rows)

    def compare_runs(self, run_a: UUID, run_b: UUID) -> dict[str, Any]:
        a = self.get_run(run_a)
        b = self.get_run(run_b)
        if a is None or b is None:
            raise ValueError("Estimation run not found")
        map_a = {r.material_name: r for r in a.results}
        map_b = {r.material_name: r for r in b.results}
        names = sorted(set(map_a) | set(map_b))
        deltas = []
        for name in names:
            ra, rb = map_a.get(name), map_b.get(name)
            def _tot(r: MaterialEstimationResult | None) -> float | None:
                if r is None:
                    return None
                vals = [v for v in (r.verified_mass_g, r.declared_mass_g, r.estimated_mass_g) if v]
                return sum(vals) if vals else None
            deltas.append(
                {
                    "material": name,
                    "run_a_total_g": _tot(ra),
                    "run_b_total_g": _tot(rb),
                    "run_a_status": ra.result_status if ra else None,
                    "run_b_status": rb.result_status if rb else None,
                }
            )
        return {"run_a": str(run_a), "run_b": str(run_b), "materials": deltas}
