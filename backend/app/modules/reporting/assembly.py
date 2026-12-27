"""Retrieve Phase 3/4B/5 data and assemble recyclai-report-v1 payloads."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.models import (
    BOMAnalysis,
    ComponentDetection,
    MaterialEstimationRun,
    PCBImageAnalysis,
    VisualBOM,
)
from app.modules.reporting.schemas import available_section, empty_section, wrap_report


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ReportAssembler:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_bom(self, bom_analysis_id: UUID | None) -> BOMAnalysis | None:
        if not bom_analysis_id:
            return None
        return self.db.scalars(
            select(BOMAnalysis)
            .where(BOMAnalysis.id == bom_analysis_id)
            .options(joinedload(BOMAnalysis.lines), joinedload(BOMAnalysis.board))
        ).unique().first()

    def get_visual_bom(self, visual_bom_id: UUID | None) -> VisualBOM | None:
        if not visual_bom_id:
            return None
        return self.db.scalars(
            select(VisualBOM)
            .where(VisualBOM.id == visual_bom_id)
            .options(joinedload(VisualBOM.lines), joinedload(VisualBOM.pcb_analysis))
        ).unique().first()

    def get_pcb(self, pcb_analysis_id: UUID | None) -> PCBImageAnalysis | None:
        if not pcb_analysis_id:
            return None
        return self.db.scalars(
            select(PCBImageAnalysis)
            .where(PCBImageAnalysis.id == pcb_analysis_id)
            .options(
                joinedload(PCBImageAnalysis.detections).joinedload(ComponentDetection.ocr_results),
                joinedload(PCBImageAnalysis.detections).joinedload(ComponentDetection.reviews),
                joinedload(PCBImageAnalysis.source_file),
            )
        ).unique().first()

    def get_estimation(self, estimation_run_id: UUID | None) -> MaterialEstimationRun | None:
        if not estimation_run_id:
            return None
        return self.db.scalars(
            select(MaterialEstimationRun)
            .where(MaterialEstimationRun.id == estimation_run_id)
            .options(joinedload(MaterialEstimationRun.results))
        ).unique().first()

    def _bom_section(self, bom: BOMAnalysis | None) -> dict[str, Any]:
        if bom is None:
            return empty_section("No BOM analysis selected")
        lines = bom.lines or []
        inventory = [
            {
                "line_id": str(line.id),
                "row_number": line.row_number,
                "part_number": line.original_part_number,
                "manufacturer": line.manufacturer,
                "description": line.description,
                "quantity": line.quantity_value,
                "quantity_raw": line.quantity,
                "reference_designators": line.reference_designators,
                "component_id": str(line.component_id) if line.component_id else None,
                "identification_status": line.identification_status.value,
                "validation_status": line.validation_status.value,
                "error_message": line.error_message,
            }
            for line in sorted(lines, key=lambda x: x.row_number)
        ]
        identified = sum(
            1
            for line in lines
            if line.identification_status.value in {"IDENTIFIED", "PARTIALLY_IDENTIFIED"}
        )
        unidentified = sum(
            1
            for line in lines
            if line.identification_status.value in {"NOT_FOUND", "AMBIGUOUS", "PENDING", "INVALID"}
        )
        warnings = [
            {
                "row_number": line.row_number,
                "part_number": line.original_part_number,
                "validation_status": line.validation_status.value,
                "error_message": line.error_message,
            }
            for line in lines
            if line.validation_status.value in {"invalid", "warning", "duplicate"} or line.error_message
        ]
        data = {
            "analysis_id": str(bom.id),
            "board_name": bom.board.name if bom.board else None,
            "analysis_status": bom.analysis_status.value,
            "total_rows": bom.total_rows,
            "valid_rows": bom.valid_rows,
            "invalid_rows": bom.invalid_rows,
            "identified_components": bom.identified_components,
            "unidentified_components": bom.unidentified_components,
            "line_identified_count": identified,
            "line_unidentified_count": unidentified,
            "component_inventory": inventory,
            "validation_warnings": warnings,
            "summary_snapshot": bom.summary_snapshot,
            "phase3_report_payload": bom.report_payload,
        }
        return available_section(data)

    def _visual_section(
        self, visual: VisualBOM | None, pcb: PCBImageAnalysis | None
    ) -> dict[str, Any]:
        if visual is None and pcb is None:
            return empty_section("No Visual BOM or PCB analysis selected")

        detections_rows: list[dict[str, Any]] = []
        if pcb is not None:
            for det in pcb.detections or []:
                ocr = det.ocr_results[0] if det.ocr_results else None
                reviews = det.reviews or []
                detections_rows.append(
                    {
                        "detection_id": str(det.id),
                        "class": det.detection_class,
                        "detection_confidence": det.detection_confidence,
                        "identification_status": det.identification_status,
                        "identification_confidence": det.identification_confidence,
                        "match_source": det.match_source,
                        "selected_component_id": (
                            str(det.selected_component_id) if det.selected_component_id else None
                        ),
                        "ocr_raw": ocr.raw_text if ocr else None,
                        "ocr_normalized": ocr.normalized_text if ocr else None,
                        "ocr_confidence": ocr.ocr_confidence if ocr else None,
                        "corrected_ocr": det.corrected_ocr_text,
                        "review_count": len(reviews),
                        "last_review_action": reviews[-1].action if reviews else None,
                        "bounding_box": det.bounding_box,
                        "crop_path": det.crop_path,
                    }
                )

        visual_lines: list[dict[str, Any]] = []
        if visual is not None:
            for line in visual.lines or []:
                visual_lines.append(
                    {
                        "line_id": str(line.id),
                        "detection_id": str(line.detection_id),
                        "part_number": line.part_number,
                        "manufacturer": line.manufacturer,
                        "quantity": line.quantity,
                        "detection_class": line.detection_class,
                        "identification_status": line.identification_status,
                        "review_status": line.review_status,
                        "ocr_text": line.ocr_text,
                        "component_id": str(line.component_id) if line.component_id else None,
                        "group_key": line.group_key,
                    }
                )

        data = {
            "visual_bom_id": str(visual.id) if visual else None,
            "visual_bom_status": visual.status if visual else None,
            "visual_bom_summary": visual.summary if visual else None,
            "transferred_bom_analysis_id": (
                str(visual.bom_analysis_id) if visual and visual.bom_analysis_id else None
            ),
            "pcb_analysis_id": str(pcb.id) if pcb else (str(visual.pcb_analysis_id) if visual else None),
            "pcb_mode": pcb.mode if pcb else None,
            "pcb_status": pcb.processing_status.value if pcb else None,
            "pcb_model_version": pcb.model_version if pcb else None,
            "source_file": (
                {
                    "id": str(pcb.source_file.id),
                    "original_filename": pcb.source_file.original_filename,
                }
                if pcb and pcb.source_file
                else None
            ),
            "processed_image_path": pcb.processed_image_path if pcb else None,
            "overlay_image_path": pcb.overlay_image_path if pcb else None,
            "detections": detections_rows,
            "visual_bom_lines": visual_lines,
            "detection_count": len(detections_rows),
            "visual_line_count": len(visual_lines),
            "note": "Visual quantities are detection counts, not verified stock or mass",
        }
        return available_section(data)

    def _material_section(self, run: MaterialEstimationRun | None) -> dict[str, Any]:
        if run is None:
            return empty_section("No material estimation run selected")
        results = run.results or []
        inventory = []
        for r in results:
            inventory.append(
                {
                    "result_id": str(r.id),
                    "material_id": str(r.material_id) if r.material_id else None,
                    "material_name": r.material_name,
                    "chemical_symbol": r.chemical_symbol,
                    "crm": r.crm,
                    "srm": r.srm,
                    "precious": r.precious,
                    "result_status": r.result_status,
                    "verified_mass_g": r.verified_mass_g,
                    "declared_mass_g": r.declared_mass_g,
                    "estimated_mass_g": r.estimated_mass_g,
                    "range_low_g": r.range_low_g,
                    "range_high_g": r.range_high_g,
                    "unknown": r.unknown,
                    "component_instance_count": r.component_instance_count,
                    "provenance": r.provenance,
                    "unit": "g",
                }
            )
        crm = [m for m in inventory if m["crm"]]
        srm = [m for m in inventory if m["srm"]]
        precious = [m for m in inventory if m["precious"]]
        unknown = [
            m
            for m in inventory
            if m["unknown"] or m["result_status"] in {"UNKNOWN", "PARTIALLY_KNOWN", "REQUIRES_REVIEW"}
        ]
        data = {
            "run_id": str(run.id),
            "methodology_version": run.methodology_version,
            "coverage": run.coverage,
            "summary": run.summary,
            "material_inventory": inventory,
            "crm_materials": crm,
            "srm_materials": srm,
            "precious_materials": precious,
            "unknown_or_incomplete": unknown,
            "phase5_report_payload": run.report_payload,
            "note": "Verified, declared, and estimated masses are separate columns; missing ≠ zero",
        }
        return available_section(data)

    def _warnings(
        self,
        bom_sec: dict,
        visual_sec: dict,
        mat_sec: dict,
        report_type: str,
    ) -> list[str]:
        warnings: list[str] = []
        if report_type in {"bom_analysis", "comprehensive"} and not bom_sec["available"]:
            warnings.append("BOM section unavailable — not fabricated")
        if report_type in {"visual_pcb", "comprehensive"} and not visual_sec["available"]:
            warnings.append("Visual PCB section unavailable — not fabricated")
        if report_type in {"material_inventory", "comprehensive"} and not mat_sec["available"]:
            warnings.append("Material inventory unavailable — not fabricated")
        if mat_sec["available"]:
            cov = (mat_sec["data"] or {}).get("coverage") or {}
            unk = cov.get("components_with_unknown_composition_qty")
            if unk:
                warnings.append(
                    f"Coverage: {unk} component quantity has unknown composition (not treated as zero)"
                )
            if (mat_sec["data"] or {}).get("unknown_or_incomplete"):
                warnings.append("Some materials are UNKNOWN or PARTIALLY_KNOWN — see inventory")
        if bom_sec["available"]:
            data = bom_sec["data"] or {}
            if data.get("invalid_rows"):
                warnings.append(f"BOM has {data['invalid_rows']} invalid row(s)")
            if data.get("unidentified_components"):
                warnings.append(f"BOM has {data['unidentified_components']} unidentified component(s)")
        if visual_sec["available"]:
            data = visual_sec["data"] or {}
            if data.get("detection_count") == 0:
                warnings.append("PCB analysis has zero detections (demo mode or no model weights)")
        return warnings

    def _executive(
        self,
        bom_sec: dict,
        visual_sec: dict,
        mat_sec: dict,
        warnings: list[str],
    ) -> dict[str, Any]:
        indicators: dict[str, Any] = {
            "bom_available": bom_sec["available"],
            "visual_available": visual_sec["available"],
            "material_available": mat_sec["available"],
            "warning_count": len(warnings),
        }
        if bom_sec["available"]:
            d = bom_sec["data"]
            indicators.update(
                {
                    "bom_total_rows": d.get("total_rows"),
                    "bom_identified": d.get("identified_components"),
                    "bom_unidentified": d.get("unidentified_components"),
                }
            )
        if visual_sec["available"]:
            d = visual_sec["data"]
            indicators.update(
                {
                    "detection_count": d.get("detection_count"),
                    "visual_line_count": d.get("visual_line_count"),
                }
            )
        if mat_sec["available"]:
            d = mat_sec["data"]
            s = d.get("summary") or {}
            indicators.update(
                {
                    "unique_materials": s.get("unique_materials"),
                    "crm_materials": s.get("crm_materials"),
                    "srm_materials": s.get("srm_materials"),
                    "precious_materials": s.get("precious_materials"),
                    "unknown_material_rows": s.get("unknown_rows"),
                    "coverage": d.get("coverage"),
                }
            )
        return {
            "indicators": indicators,
            "headline": "RECYCLAI analysis export — unknown quantities are not zero",
        }

    def build(
        self,
        *,
        report_type: str,
        bom_analysis_id: UUID | None = None,
        visual_bom_id: UUID | None = None,
        pcb_analysis_id: UUID | None = None,
        estimation_run_id: UUID | None = None,
        title: str | None = None,
    ) -> dict[str, Any]:
        bom = self.get_bom(bom_analysis_id)
        visual = self.get_visual_bom(visual_bom_id)
        pcb_id = pcb_analysis_id
        if pcb_id is None and visual is not None:
            pcb_id = visual.pcb_analysis_id
        pcb = self.get_pcb(pcb_id)
        run = self.get_estimation(estimation_run_id)

        if report_type == "bom_analysis" and bom is None:
            raise ValueError("bom_analysis_id is required for BOM Analysis Report")
        if report_type == "visual_pcb" and visual is None and pcb is None:
            raise ValueError("visual_bom_id or pcb_analysis_id is required for Visual PCB Report")
        if report_type == "material_inventory" and run is None:
            raise ValueError("estimation_run_id is required for Material Inventory Report")
        if report_type == "comprehensive" and bom is None and visual is None and pcb is None and run is None:
            raise ValueError("Provide at least one of BOM, Visual BOM/PCB, or estimation run")

        bom_sec = (
            self._bom_section(bom)
            if report_type in {"bom_analysis", "comprehensive"}
            else empty_section("Not included in this report type")
        )
        visual_sec = (
            self._visual_section(visual, pcb)
            if report_type in {"visual_pcb", "comprehensive"}
            else empty_section("Not included in this report type")
        )
        mat_sec = (
            self._material_section(run)
            if report_type in {"material_inventory", "comprehensive"}
            else empty_section("Not included in this report type")
        )

        # For single-type reports, still populate the primary section fully
        if report_type == "bom_analysis":
            bom_sec = self._bom_section(bom)
        elif report_type == "visual_pcb":
            visual_sec = self._visual_section(visual, pcb)
        elif report_type == "material_inventory":
            mat_sec = self._material_section(run)

        warnings = self._warnings(bom_sec, visual_sec, mat_sec, report_type)
        executive = self._executive(bom_sec, visual_sec, mat_sec, warnings)
        titles = {
            "bom_analysis": "BOM Analysis Report",
            "visual_pcb": "Visual PCB Analysis Report",
            "material_inventory": "Material Inventory Report",
            "comprehensive": "Comprehensive Product Report",
        }
        return wrap_report(
            report_type=report_type,
            title=title or titles.get(report_type, "RECYCLAI Report"),
            generated_at=_now(),
            source_ids={
                "bom_analysis_id": str(bom.id) if bom else None,
                "visual_bom_id": str(visual.id) if visual else None,
                "pcb_analysis_id": str(pcb.id) if pcb else None,
                "estimation_run_id": str(run.id) if run else None,
            },
            sections={
                "bom": bom_sec,
                "visual_pcb": visual_sec,
                "material_inventory": mat_sec,
                "coverage_and_limitations": available_section(
                    {
                        "warnings": warnings,
                        "material_coverage": (mat_sec.get("data") or {}).get("coverage")
                        if mat_sec["available"]
                        else None,
                        "limitations": [
                            "Missing sections were unavailable at generation time",
                            "Estimated values must not be read as verified facts",
                        ],
                    }
                ),
                "evidence_and_sources": available_section(
                    {
                        "bom_sources": ((bom_sec.get("data") or {}).get("phase3_report_payload") or {}).get(
                            "sources"
                        )
                        if bom_sec["available"]
                        else [],
                        "material_provenance_note": (
                            "See each material_inventory row.provenance for mass and composition evidence IDs"
                            if mat_sec["available"]
                            else "Material section unavailable"
                        ),
                        "vision_artifacts": {
                            "processed_image_path": (visual_sec.get("data") or {}).get("processed_image_path")
                            if visual_sec["available"]
                            else None,
                            "overlay_image_path": (visual_sec.get("data") or {}).get("overlay_image_path")
                            if visual_sec["available"]
                            else None,
                        },
                    }
                ),
            },
            warnings=warnings,
            executive_summary=executive,
        )
