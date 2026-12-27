"""Read-only assistant tools wrapping existing Phase 1B–6A services."""

from __future__ import annotations

from typing import Any, Callable
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    BOMAnalysis,
    GeneratedReport,
    MaterialEstimationRun,
    VisualBOM,
)
from app.modules.agent.evidence import evidence_ref, from_estimation_result, from_material_kb
from app.modules.bom.service import BOMAnalysisService
from app.modules.crm_srm.knowledge_interface import MaterialKnowledgeInterface
from app.modules.identification.service import ComponentIdentificationService
from app.modules.mass_estimation.service import MaterialEstimationService
from app.modules.reporting.service import ReportingService
from app.modules.vision.integration import VisionIntegrationService


class AssistantTools:
    """Validated, read-only tools. No arbitrary SQL, no writes, no filesystem escapes."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.kb = MaterialKnowledgeInterface(db)
        self.components = ComponentIdentificationService(db)
        self.bom = BOMAnalysisService(db)
        self.estimation = MaterialEstimationService(db)
        self.vision = VisionIntegrationService(db)
        self.reports = ReportingService(db)

    def registry(self) -> dict[str, Callable[..., dict[str, Any]]]:
        return {
            "search_materials": self.search_materials,
            "get_material_details": self.get_material_details,
            "search_components": self.search_components,
            "get_component_details": self.get_component_details,
            "get_bom_summary": self.get_bom_summary,
            "get_visual_bom": self.get_visual_bom,
            "get_material_inventory": self.get_material_inventory,
            "get_estimation_provenance": self.get_estimation_provenance,
            "get_coverage_metrics": self.get_coverage_metrics,
            "compare_bom_analyses": self.compare_bom_analyses,
            "get_report_details": self.get_report_details,
            "search_evidence": self.search_evidence,
            "list_analysis_context": self.list_analysis_context,
            "get_evidence_quality": self.get_evidence_quality,
            "explain_datasheet_extraction": self.explain_datasheet_extraction,
            "explain_pcb_detection_uncertainty": self.explain_pcb_detection_uncertainty,
            "get_dataset_coverage": self.get_dataset_coverage,
            "get_manufacturer_coverage": self.get_manufacturer_coverage,
        }

    def run(self, name: str, **kwargs: Any) -> dict[str, Any]:
        fn = self.registry().get(name)
        if fn is None:
            return {"ok": False, "error": f"Unknown tool: {name}", "data": None, "evidence": []}
        try:
            return fn(**kwargs)
        except ValueError as exc:
            return {"ok": False, "error": str(exc), "data": None, "evidence": []}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": f"Tool failed: {exc}", "data": None, "evidence": []}

    def search_materials(self, query: str = "", classification: str | None = None) -> dict[str, Any]:
        if classification:
            rows = self.kb.materials_by_type(classification)
            evidence = [
                evidence_ref(
                    source_type="REGULATORY_CLASSIFICATION",
                    source_id=r["id"],
                    related_material_id=r["id"],
                    statement=f"{r['name']} listed under {classification.upper()}",
                    route=f"/knowledge/{r['id']}",
                )
                for r in rows[:50]
            ]
            return {"ok": True, "data": {"materials": rows[:50]}, "evidence": evidence}
        matches = self.kb.lookup(query)
        evidence = [
            evidence_ref(
                source_type="MATERIAL_KB",
                source_id=m["material_id"],
                related_material_id=m["material_id"],
                statement=f"Lookup match {m['name']} score={m['score']}",
                route=f"/knowledge/{m['material_id']}",
                value={"crm": m.get("crm"), "srm": m.get("srm"), "precious": m.get("precious")},
            )
            for m in matches
        ]
        return {"ok": True, "data": {"matches": matches}, "evidence": evidence}

    def get_material_details(self, material_id: str) -> dict[str, Any]:
        mid = UUID(material_id)
        meta = self.kb.get_metadata(mid)
        if meta is None:
            raise ValueError("Material not found")
        classification = self.kb.get_regulatory_classification(mid)
        sources = self.kb.get_source_references(mid)
        return {
            "ok": True,
            "data": {"metadata": meta, "classification": classification, "sources": sources},
            "evidence": from_material_kb(mid, meta, classification, sources),
        }

    def search_components(self, query: str = "", manufacturer: str | None = None) -> dict[str, Any]:
        items, _total = self.components.search_component(q=query or None, manufacturer=manufacturer, limit=25)
        data = []
        evidence = []
        for item in items:
            cid = str(item.id)
            pn = item.part_number
            mfr = item.manufacturer.name if item.manufacturer else None
            data.append({"component_id": cid, "part_number": pn, "manufacturer": mfr})
            evidence.append(
                evidence_ref(
                    source_type="COMPONENT_IDENTIFICATION",
                    source_id=cid,
                    related_component_id=cid,
                    statement=f"Component {pn}",
                    route=f"/components/{cid}",
                )
            )
        return {"ok": True, "data": {"components": data}, "evidence": evidence}

    def get_component_details(self, component_id: str) -> dict[str, Any]:
        component = self.components.get_component(UUID(component_id))
        if component is None:
            raise ValueError("Component not found")
        materials = []
        evidence = []
        for mat in component.materials or []:
            materials.append(
                {
                    "name": mat.original_material_name,
                    "material_id": str(mat.material_id) if mat.material_id else None,
                    "mass_value": mat.mass_value,
                    "mass_fraction": mat.mass_fraction,
                    "unit": mat.unit,
                    "verification_status": mat.verification_status.value,
                    "estimation_status": mat.estimation_status.value,
                    "evidence_type": mat.evidence_type.value,
                }
            )
            evidence.append(
                evidence_ref(
                    source_type="MATERIAL_COMPOSITION_EVIDENCE"
                    if mat.mass_value or mat.mass_fraction
                    else "COMPONENT_IDENTIFICATION",
                    source_id=str(mat.id),
                    related_component_id=str(component.id),
                    related_material_id=str(mat.material_id) if mat.material_id else None,
                    verification_status=mat.verification_status.value,
                    statement=f"{mat.original_material_name} on {component.part_number}",
                    route=f"/components/{component.id}",
                    value={"mass_value": mat.mass_value, "mass_fraction": mat.mass_fraction, "unit": mat.unit},
                )
            )
        mass_rows = self.estimation.list_component_mass(component.id)
        composition = self.estimation.list_composition(component.id)
        active = self.estimation.active_mass(component.id)
        datasheet_meta = []
        for ds in component.datasheets or []:
            datasheet_meta.append(
                {
                    "id": str(ds.id),
                    "title": ds.title,
                    "extraction_status": ds.extraction_status,
                    "verification_status": ds.verification_status.value,
                    "has_extracted_metadata": bool(ds.extracted_metadata),
                }
            )
            if ds.extracted_metadata:
                evidence.append(
                    evidence_ref(
                        source_type="MANUFACTURER_DATASHEET_EXTRACTION",
                        source_id=str(ds.id),
                        related_component_id=str(component.id),
                        verification_status=ds.verification_status.value,
                        statement=f"Datasheet extraction on {ds.title} (unverified until review)",
                        route=f"/components/{component.id}",
                        value={"extraction_status": ds.extraction_status},
                    )
                )
        return {
            "ok": True,
            "data": {
                "component_id": str(component.id),
                "part_number": component.part_number,
                "manufacturer": component.manufacturer.name if component.manufacturer else None,
                "phase2_materials": materials,
                "datasheets": datasheet_meta,
                "mass_evidence_count": len(mass_rows),
                "composition_evidence_count": len(composition),
                "active_mass_g": active.normalized_value_g if active else None,
                "caveat": "Estimates are not verified declarations; PCB detections are not material proof.",
            },
            "evidence": evidence,
        }

    def get_evidence_quality(self, component_id: str) -> dict[str, Any]:
        from app.modules.composition.evidence_quality import evidence_quality_report

        report = evidence_quality_report(self.db, UUID(component_id))
        evidence = [
            evidence_ref(
                source_type="EVIDENCE_QUALITY_REPORT",
                source_id=component_id,
                related_component_id=component_id,
                statement=f"Evidence buckets={report.get('bucket_counts')}",
                route=f"/components/{component_id}",
                value={"bucket_counts": report.get("bucket_counts")},
            )
        ]
        return {"ok": True, "data": report, "evidence": evidence}

    def explain_datasheet_extraction(self, text: str = "", filename: str | None = None) -> dict[str, Any]:
        from app.modules.documents.datasheet_extraction import extract_datasheet_fields

        if not (text or "").strip():
            raise ValueError("text is required for datasheet extraction explanation")
        report = extract_datasheet_fields(text, filename=filename)
        evidence = [
            evidence_ref(
                source_type="DATASHEET_TEXT_EXTRACTION",
                source_id=filename or "inline-text",
                statement="Regex field extraction — extracted_unverified until human review",
                verification_status="unverified",
                value={
                    "policy": report.get("policy"),
                    "fields_present": [
                        k
                        for k, v in (report.get("fields") or {}).items()
                        if (v or {}).get("evidence_class") != "missing"
                    ],
                },
            )
        ]
        return {
            "ok": True,
            "data": {
                **report,
                "assistant_note": (
                    "Distinguish explicit manufacturer statements from extracted_unverified and inferred fields. "
                    "Mass is never computed from package dimensions."
                ),
            },
            "evidence": evidence,
        }

    def explain_pcb_detection_uncertainty(self, visual_bom_id: str | None = None) -> dict[str, Any]:
        """Explain that PCB detections/OCR are unconfirmed without review; not material composition."""
        data: dict[str, Any] = {
            "policy": {
                "detections_are_not_confirmed_part_numbers": True,
                "ocr_is_not_identification": True,
                "pcb_image_is_not_material_composition_evidence": True,
                "review_required_for_visual_bom_lines": True,
            },
            "message": (
                "PCB vision detections and OCR text are unconfirmed until a reviewer links them to catalog "
                "components. They do not establish CRM/SRM status or component mass."
            ),
        }
        evidence = [
            evidence_ref(
                source_type="VISION_UNCERTAINTY_POLICY",
                source_id=visual_bom_id or "policy",
                statement=data["message"],
                verification_status="UNCONFIRMED_UNLESS_REVIEWED",
                route="/vision" if not visual_bom_id else f"/vision/bom/{visual_bom_id}",
            )
        ]
        if visual_bom_id:
            vb = self.get_visual_bom(visual_bom_id=visual_bom_id)
            if vb.get("ok"):
                data["visual_bom"] = vb["data"]
                evidence.extend(vb.get("evidence") or [])
        return {"ok": True, "data": data, "evidence": evidence}

    def get_dataset_coverage(self) -> dict[str, Any]:
        """Summarize local vision dataset coverage from quality gates (no fabricated counts)."""
        from pathlib import Path

        from app.modules.vision.dataset.quality_gates import evaluate_quality_gates

        # Prefer repo data/vision relative to backend cwd or parents
        candidates = [
            Path("data/vision"),
            Path("../data/vision"),
            Path(__file__).resolve().parents[4] / "data" / "vision",
        ]
        root = next((p for p in candidates if p.exists()), candidates[0])
        report = evaluate_quality_gates(root)
        evidence = [
            evidence_ref(
                source_type="DATASET_QUALITY_GATES",
                source_id=str(root),
                statement=f"Dataset gates={report.get('overall_status')} failed={report.get('failed')}",
                verification_status=str(report.get("overall_status")),
                value=report.get("statistics"),
            )
        ]
        return {
            "ok": True,
            "data": {
                "overall_status": report.get("overall_status"),
                "statistics": report.get("statistics"),
                "failed": report.get("failed"),
                "assistant_note": (
                    "Synthetic fixtures are separate from genuine labelled PCB data. "
                    "Do not claim field detection accuracy while gates are blocked."
                ),
            },
            "evidence": evidence,
        }

    def get_manufacturer_coverage(self, component_id: str | None = None) -> dict[str, Any]:
        from app.modules.composition.manufacturer_coverage import coverage_for_component, coverage_summary

        if component_id:
            data = coverage_for_component(self.db, UUID(component_id))
            evidence = [
                evidence_ref(
                    source_type="MANUFACTURER_EVIDENCE_COVERAGE",
                    source_id=component_id,
                    related_component_id=component_id,
                    statement=f"Coverage tier={data.get('coverage_tier')}",
                    route=f"/components/{component_id}",
                    value={"tier": data.get("coverage_tier")},
                )
            ]
            return {"ok": True, "data": data, "evidence": evidence}
        data = coverage_summary(self.db)
        evidence = [
            evidence_ref(
                source_type="MANUFACTURER_EVIDENCE_COVERAGE",
                source_id="summary",
                statement=f"Tier={data.get('tier_counts')}",
                value=data.get("tier_counts"),
            )
        ]
        return {"ok": True, "data": data, "evidence": evidence}

    def get_bom_summary(self, bom_analysis_id: str) -> dict[str, Any]:
        analysis = self.bom.get_analysis(UUID(bom_analysis_id))
        if analysis is None:
            raise ValueError("BOM analysis not found")
        unidentified = [
            {
                "row": line.row_number,
                "part_number": line.original_part_number,
                "status": line.identification_status.value,
            }
            for line in analysis.lines or []
            if line.identification_status.value in {"NOT_FOUND", "AMBIGUOUS", "PENDING", "INVALID"}
        ]
        evidence = [
            evidence_ref(
                source_type="BOM_ANALYSIS",
                source_id=str(analysis.id),
                statement=f"BOM status={analysis.analysis_status.value} rows={analysis.total_rows}",
                route=f"/bom/{analysis.id}",
                value={
                    "identified": analysis.identified_components,
                    "unidentified": analysis.unidentified_components,
                },
            )
        ]
        return {
            "ok": True,
            "data": {
                "bom_analysis_id": str(analysis.id),
                "board_name": analysis.board.name if analysis.board else None,
                "status": analysis.analysis_status.value,
                "total_rows": analysis.total_rows,
                "valid_rows": analysis.valid_rows,
                "invalid_rows": analysis.invalid_rows,
                "identified_components": analysis.identified_components,
                "unidentified_components": analysis.unidentified_components,
                "unidentified_lines": unidentified[:50],
                "summary_snapshot": analysis.summary_snapshot,
                "materials_snapshot": analysis.materials_snapshot,
            },
            "evidence": evidence,
        }

    def get_visual_bom(self, visual_bom_id: str | None = None, pcb_analysis_id: str | None = None) -> dict[str, Any]:
        if visual_bom_id:
            visual = self.vision.get_visual_bom(UUID(visual_bom_id))
            if visual is None:
                raise ValueError("Visual BOM not found")
            lines = [
                {
                    "detection_id": str(line.detection_id),
                    "part_number": line.part_number,
                    "identification_status": line.identification_status,
                    "review_status": line.review_status,
                    "quantity": line.quantity,
                    "ocr_text": line.ocr_text,
                    "note": "quantity is detection count, not confirmed stock/mass",
                }
                for line in visual.lines or []
            ]
            evidence = [
                evidence_ref(
                    source_type="VISUAL_BOM",
                    source_id=str(visual.id),
                    statement=f"Visual BOM status={visual.status} lines={len(lines)}",
                    route=f"/vision/bom/{visual.id}",
                    verification_status="UNCONFIRMED_UNLESS_REVIEWED",
                )
            ]
            return {
                "ok": True,
                "data": {
                    "visual_bom_id": str(visual.id),
                    "status": visual.status,
                    "summary": visual.summary,
                    "lines": lines,
                    "caveat": "OCR is not a confirmed part number; detections are not confirmed IDs without review",
                },
                "evidence": evidence,
            }
        raise ValueError("visual_bom_id is required")

    def get_material_inventory(self, estimation_run_id: str) -> dict[str, Any]:
        run = self.estimation.get_run(UUID(estimation_run_id))
        if run is None:
            raise ValueError("Estimation run not found")
        inventory = []
        evidence = []
        for r in run.results or []:
            row = {
                "result_id": str(r.id),
                "material_name": r.material_name,
                "chemical_symbol": r.chemical_symbol,
                "crm": r.crm,
                "srm": r.srm,
                "precious": r.precious,
                "result_status": r.result_status,
                "verified_mass_g": r.verified_mass_g,
                "declared_mass_g": r.declared_mass_g,
                "estimated_mass_g": r.estimated_mass_g,
                "unknown": r.unknown,
                "unit": "g",
            }
            inventory.append(row)
            evidence.extend(from_estimation_result({**row, "material_id": str(r.material_id) if r.material_id else None, "provenance": r.provenance}))
        return {
            "ok": True,
            "data": {
                "run_id": str(run.id),
                "methodology_version": run.methodology_version,
                "coverage": run.coverage,
                "summary": run.summary,
                "inventory": inventory,
                "note": "Verified/declared/estimated are separate; missing ≠ zero",
            },
            "evidence": evidence[:100],
        }

    def get_estimation_provenance(self, estimation_run_id: str, material_name: str | None = None) -> dict[str, Any]:
        inv = self.get_material_inventory(estimation_run_id)
        if not inv["ok"]:
            return inv
        rows = inv["data"]["inventory"]
        if material_name:
            needle = material_name.lower()
            rows = [r for r in rows if needle in (r["material_name"] or "").lower() or needle == (r.get("chemical_symbol") or "").lower()]
        return {
            "ok": True,
            "data": {"rows": rows, "methodology_version": inv["data"]["methodology_version"]},
            "evidence": inv["evidence"],
        }

    def get_coverage_metrics(self, estimation_run_id: str) -> dict[str, Any]:
        run = self.estimation.get_run(UUID(estimation_run_id))
        if run is None:
            raise ValueError("Estimation run not found")
        return {
            "ok": True,
            "data": {"coverage": run.coverage, "summary": run.summary, "warnings": []},
            "evidence": [
                evidence_ref(
                    source_type="ESTIMATION_CALCULATION",
                    source_id=str(run.id),
                    statement="Stored Phase 5 coverage metrics",
                    route="/materials",
                    value=run.coverage,
                )
            ],
        }

    def compare_bom_analyses(self, bom_a_id: str, bom_b_id: str) -> dict[str, Any]:
        a = self.get_bom_summary(bom_a_id)
        b = self.get_bom_summary(bom_b_id)
        if not a["ok"] or not b["ok"]:
            raise ValueError(a.get("error") or b.get("error") or "BOM compare failed")
        da, db_ = a["data"], b["data"]
        # Optional estimation compare if both have runs
        runs_a = self.estimation.list_runs(bom_analysis_id=UUID(bom_a_id), limit=1)[0]
        runs_b = self.estimation.list_runs(bom_analysis_id=UUID(bom_b_id), limit=1)[0]
        est_compare = None
        warnings = []
        if runs_a and runs_b:
            est_compare = self.estimation.compare_runs(runs_a[0].id, runs_b[0].id)
            if runs_a[0].methodology_version != runs_b[0].methodology_version:
                warnings.append("Estimation methodology versions differ — interpret deltas cautiously")
        else:
            warnings.append("One or both BOMs lack an estimation run — material inventory compare limited")
        return {
            "ok": True,
            "data": {
                "bom_a": {
                    "id": da["bom_analysis_id"],
                    "identified": da["identified_components"],
                    "unidentified": da["unidentified_components"],
                    "total_rows": da["total_rows"],
                },
                "bom_b": {
                    "id": db_["bom_analysis_id"],
                    "identified": db_["identified_components"],
                    "unidentified": db_["unidentified_components"],
                    "total_rows": db_["total_rows"],
                },
                "deltas": {
                    "identified": (da["identified_components"] or 0) - (db_["identified_components"] or 0),
                    "unidentified": (da["unidentified_components"] or 0) - (db_["unidentified_components"] or 0),
                    "total_rows": (da["total_rows"] or 0) - (db_["total_rows"] or 0),
                },
                "estimation_compare": est_compare,
                "warnings": warnings,
                "note": "Deltas are factual differences, not claims of improvement",
            },
            "evidence": a["evidence"] + b["evidence"],
        }

    def get_report_details(self, report_id: str) -> dict[str, Any]:
        row = self.reports.get_report(UUID(report_id))
        if row is None:
            raise ValueError("Report not found")
        return {
            "ok": True,
            "data": {
                "id": str(row.id),
                "report_type": row.report_type,
                "format": row.format,
                "status": row.status,
                "warnings": row.warnings,
                "schema_version": row.schema_version,
                "source_ids": {
                    "bom_analysis_id": str(row.bom_analysis_id) if row.bom_analysis_id else None,
                    "estimation_run_id": str(row.estimation_run_id) if row.estimation_run_id else None,
                    "visual_bom_id": str(row.visual_bom_id) if row.visual_bom_id else None,
                },
                "executive_summary": (row.payload_snapshot or {}).get("executive_summary"),
            },
            "evidence": [
                evidence_ref(
                    source_type="GENERATED_REPORT",
                    source_id=str(row.id),
                    statement=f"Report {row.report_type} {row.format} status={row.status}",
                    route="/reports",
                    verification_status=row.status,
                )
            ],
        }

    def search_evidence(
        self,
        *,
        component_id: str | None = None,
        material_name: str | None = None,
        estimation_run_id: str | None = None,
    ) -> dict[str, Any]:
        evidence: list[dict] = []
        data: dict[str, Any] = {}
        if component_id:
            det = self.get_component_details(component_id)
            data["component"] = det["data"]
            evidence.extend(det["evidence"])
        if estimation_run_id:
            prov = self.get_estimation_provenance(estimation_run_id, material_name)
            data["estimation"] = prov["data"]
            evidence.extend(prov["evidence"])
        if material_name and not estimation_run_id:
            found = self.search_materials(query=material_name)
            data["materials"] = found["data"]
            evidence.extend(found["evidence"])
        if not evidence:
            return {
                "ok": True,
                "data": {"message": "No supporting evidence found for the given filters"},
                "evidence": [],
            }
        return {"ok": True, "data": data, "evidence": evidence}

    def list_analysis_context(self) -> dict[str, Any]:
        boms = list(self.db.scalars(select(BOMAnalysis).order_by(BOMAnalysis.created_at.desc()).limit(20)).all())
        visuals = list(self.db.scalars(select(VisualBOM).order_by(VisualBOM.created_at.desc()).limit(20)).all())
        runs = list(
            self.db.scalars(select(MaterialEstimationRun).order_by(MaterialEstimationRun.created_at.desc()).limit(20)).all()
        )
        reports = list(
            self.db.scalars(select(GeneratedReport).order_by(GeneratedReport.created_at.desc()).limit(20)).all()
        )
        return {
            "ok": True,
            "data": {
                "bom_analyses": [{"id": str(b.id), "status": b.analysis_status.value} for b in boms],
                "visual_boms": [{"id": str(v.id), "status": v.status} for v in visuals],
                "estimation_runs": [
                    {"id": str(r.id), "methodology": r.methodology_version, "bom_analysis_id": str(r.bom_analysis_id) if r.bom_analysis_id else None}
                    for r in runs
                ],
                "reports": [{"id": str(r.id), "type": r.report_type, "format": r.format} for r in reports],
            },
            "evidence": [],
        }
