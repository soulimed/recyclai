"""Review workflow, Visual BOM, and Phase 3 transfer — Phase 4B."""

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
    BOMAnalysisStatus,
    BOMLine,
    BOMLineIdentificationStatus,
    BOMLineValidationStatus,
    ComponentDetection,
    ElectronicComponent,
    PCBImageAnalysis,
    VisionReview,
    VisualBOM,
    VisualBOMLine,
)
from app.modules.bom.service import BOMAnalysisService
from app.modules.vision.matching import (
    STATUS_AMBIGUOUS,
    STATUS_CANDIDATE,
    STATUS_IDENTIFIED,
    STATUS_REQUIRES_REVIEW,
    STATUS_UNIDENTIFIED,
    is_human_verified_identity,
    VisionMatchingService,
    _primary_ocr,
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class VisionIntegrationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.matching = VisionMatchingService(db)
        self.bom = BOMAnalysisService(db)

    def review_detection(
        self,
        detection_id: UUID,
        *,
        action: str,
        component_id: UUID | None = None,
        match_id: UUID | None = None,
        corrected_ocr: str | None = None,
        notes: str | None = None,
        reviewer_id: str | None = None,
        reviewer_email: str | None = None,
    ) -> ComponentDetection:
        detection = self.matching.get_detection(detection_id)
        if detection is None:
            raise ValueError("Detection not found")
        raw, effective, _, _ = _primary_ocr(detection)
        previous = detection.identification_status
        original_ocr = raw
        reviewed_at = _now()

        if action == "confirm":
            selected_component = component_id
            if match_id and not selected_component:
                match = self.db.get(VisionComponentMatch, match_id)
                if match is None or match.detection_id != detection.id:
                    raise ValueError("Match not found for detection")
                selected_component = match.component_id
            if selected_component is None:
                raise ValueError("component_id or match_id required to confirm")
            component = self.db.get(ElectronicComponent, selected_component)
            if component is None:
                raise ValueError("Component not found")
            for m in detection.matches or []:
                m.is_selected = m.component_id == selected_component
            detection.selected_component_id = selected_component
            detection.identification_status = STATUS_IDENTIFIED
            detection.identification_confidence = 1.0
            detection.match_source = "human_reviewed"
            new_status = STATUS_IDENTIFIED

        elif action == "reject":
            for m in detection.matches or []:
                m.is_selected = False
            detection.selected_component_id = None
            detection.identification_status = STATUS_UNIDENTIFIED
            detection.identification_confidence = None
            detection.match_source = "human_reviewed"
            new_status = STATUS_UNIDENTIFIED

        elif action == "mark_unidentified":
            detection.selected_component_id = None
            detection.identification_status = STATUS_UNIDENTIFIED
            detection.identification_confidence = None
            detection.match_source = "human_reviewed"
            new_status = STATUS_UNIDENTIFIED

        elif action == "correct_ocr":
            if not corrected_ocr or not corrected_ocr.strip():
                raise ValueError("corrected_ocr required")
            # Preserve machine OCR rows; store correction on detection
            detection.corrected_ocr_text = corrected_ocr.strip()
            self.db.add(
                VisionReview(
                    id=uuid.uuid4(),
                    detection_id=detection.id,
                    action=action,
                    original_ocr_text=original_ocr,
                    corrected_ocr_text=corrected_ocr.strip(),
                    previous_status=previous,
                    new_status=previous,
                    notes=notes,
                    snapshot={"identification_status": previous},
                )
            )
            self.db.commit()
            # Retry identification with corrected text
            return self.matching.associate_detection(detection.id)

        elif action == "retry_identification":
            detection.match_source = None
            self.db.add(
                VisionReview(
                    id=uuid.uuid4(),
                    detection_id=detection.id,
                    action=action,
                    original_ocr_text=original_ocr,
                    corrected_ocr_text=detection.corrected_ocr_text,
                    previous_status=previous,
                    new_status=previous,
                    notes=notes,
                )
            )
            self.db.commit()
            return self.matching.associate_detection(detection.id)

        else:
            raise ValueError(f"Unsupported review action: {action}")

        self.db.add(
            VisionReview(
                id=uuid.uuid4(),
                detection_id=detection.id,
                action=action,
                selected_component_id=detection.selected_component_id,
                selected_match_id=match_id,
                original_ocr_text=original_ocr,
                corrected_ocr_text=corrected_ocr or detection.corrected_ocr_text,
                previous_status=previous,
                new_status=new_status,
                notes=notes,
                snapshot={
                    "match_source": detection.match_source,
                    "ocr_effective": effective,
                    "human_reviewed": True,
                    "verification_decision": action,
                    "reviewer_id": reviewer_id,
                    "reviewer_email": reviewer_email,
                    "reviewed_at": reviewed_at,
                    "selected_component_id": str(detection.selected_component_id)
                    if detection.selected_component_id
                    else None,
                    "evidence": {
                        "detection_confidence": detection.detection_confidence,
                        "identification_confidence": detection.identification_confidence,
                        "detection_class": detection.detection_class,
                    },
                },
            )
        )
        self.db.commit()
        return self.matching.get_detection(detection_id)  # type: ignore[return-value]

    def generate_visual_bom(self, pcb_analysis_id: UUID) -> VisualBOM:
        pcb = self.db.scalar(
            select(PCBImageAnalysis)
            .where(PCBImageAnalysis.id == pcb_analysis_id)
            .options(
                joinedload(PCBImageAnalysis.detections)
                .joinedload(ComponentDetection.ocr_results),
                joinedload(PCBImageAnalysis.detections)
                .joinedload(ComponentDetection.matches),
                joinedload(PCBImageAnalysis.detections)
                .joinedload(ComponentDetection.selected_component)
                .joinedload(ElectronicComponent.manufacturer),
            )
        )
        if pcb is None:
            raise ValueError("PCB analysis not found")

        # Ensure association attempted
        for det in pcb.detections:
            if det.identification_status == "DETECTED" and (det.ocr_results or det.corrected_ocr_text):
                self.matching.associate_detection(det.id)
        pcb = self.db.scalar(
            select(PCBImageAnalysis)
            .where(PCBImageAnalysis.id == pcb_analysis_id)
            .options(
                joinedload(PCBImageAnalysis.detections).joinedload(ComponentDetection.ocr_results),
                joinedload(PCBImageAnalysis.detections).joinedload(ComponentDetection.matches),
                joinedload(PCBImageAnalysis.detections)
                .joinedload(ComponentDetection.selected_component)
                .joinedload(ElectronicComponent.manufacturer),
                joinedload(PCBImageAnalysis.detections).joinedload(ComponentDetection.reviews),
            )
        )
        assert pcb is not None

        visual = VisualBOM(
            id=uuid.uuid4(),
            pcb_analysis_id=pcb.id,
            status="generated",
        )
        self.db.add(visual)
        self.db.flush()

        # One line per detection; group_key for aggregation display
        group_counts: dict[str, int] = defaultdict(int)
        line_specs: list[dict[str, Any]] = []
        for det in pcb.detections:
            raw, effective, ocr_conf, _ = _primary_ocr(det)
            component = det.selected_component
            mfr = component.manufacturer.name if component and component.manufacturer else None
            pn = component.part_number if component else None
            if is_human_verified_identity(det) and component:
                group_key = f"component:{component.id}"
            else:
                group_key = f"detection:{det.id}"
            group_counts[group_key] += 1
            if det.match_source == "human_reviewed":
                review_status = "human_reviewed"
            elif det.match_source == "ocr_exact_pending_review":
                review_status = "pending_human_review"
            elif det.match_source == "automatic":
                review_status = "legacy_automatic_untrusted"
            else:
                review_status = "unreviewed"
            selected_match = next((m for m in (det.matches or []) if m.is_selected), None)
            evidence = {
                "detection_confidence": det.detection_confidence,
                "ocr_confidence": ocr_conf,
                "identification_confidence": det.identification_confidence,
                "ocr_raw": raw,
                "ocr_effective": effective,
                "corrected_ocr": det.corrected_ocr_text,
                "match_source": det.match_source,
                "selected_match_method": selected_match.matching_method if selected_match else None,
                "note": "Confidences are not combined into a single score",
            }
            line_specs.append(
                {
                    "detection": det,
                    "group_key": group_key,
                    "mfr": mfr,
                    "pn": pn,
                    "ocr_text": det.corrected_ocr_text or raw,
                    "ocr_conf": ocr_conf,
                    "review_status": review_status,
                    "evidence": evidence,
                    "component_id": component.id if component else None,
                }
            )

        for spec in line_specs:
            det = spec["detection"]
            self.db.add(
                VisualBOMLine(
                    id=uuid.uuid4(),
                    visual_bom_id=visual.id,
                    detection_id=det.id,
                    component_id=spec["component_id"],
                    group_key=spec["group_key"],
                    quantity=group_counts[spec["group_key"]],
                    detection_class=det.detection_class,
                    ocr_text=spec["ocr_text"],
                    ocr_confidence=spec["ocr_conf"],
                    detection_confidence=det.detection_confidence,
                    identification_confidence=det.identification_confidence,
                    identification_status=det.identification_status,
                    review_status=spec["review_status"],
                    manufacturer=spec["mfr"],
                    part_number=spec["pn"],
                    bounding_box=det.bounding_box,
                    crop_path=det.crop_path,
                    evidence=spec["evidence"],
                )
            )

        identified = sum(1 for s in line_specs if is_human_verified_identity(s["detection"]))
        unidentified = sum(
            1
            for s in line_specs
            if s["detection"].identification_status
            in {STATUS_UNIDENTIFIED, "DETECTED", "OCR_AVAILABLE"}
        )
        ambiguous = sum(
            1
            for s in line_specs
            if s["detection"].identification_status in {STATUS_AMBIGUOUS, STATUS_CANDIDATE, STATUS_REQUIRES_REVIEW}
        )
        visual.summary = {
            "total_detections": len(line_specs),
            "identified": identified,
            "unidentified": unidentified,
            "ambiguous_or_review": ambiguous,
            "unique_groups": len(group_counts),
            "quantity_definition": "Quantity = count of distinct detections in a group (not inferred physical stock)",
            "pcb_analysis_id": str(pcb.id),
            "mode": pcb.mode,
        }
        self.db.commit()
        return self.get_visual_bom(visual.id)  # type: ignore[return-value]

    def get_visual_bom(self, visual_bom_id: UUID) -> VisualBOM | None:
        return self.db.scalar(
            select(VisualBOM)
            .where(VisualBOM.id == visual_bom_id)
            .options(
                joinedload(VisualBOM.lines).joinedload(VisualBOMLine.detection),
                joinedload(VisualBOM.lines).joinedload(VisualBOMLine.component),
                joinedload(VisualBOM.pcb_analysis),
            )
        )

    def list_visual_boms(self, *, limit: int = 50, offset: int = 0) -> tuple[list[VisualBOM], int]:
        rows = list(
            self.db.scalars(select(VisualBOM).order_by(VisualBOM.created_at.desc())).all()
        )
        return rows[offset : offset + limit], len(rows)

    def transfer_to_phase3(
        self,
        visual_bom_id: UUID,
        *,
        board_name: str | None = None,
        only_confirmed: bool = True,
        auto_analyze: bool = True,
    ) -> dict[str, Any]:
        visual = self.get_visual_bom(visual_bom_id)
        if visual is None:
            raise ValueError("Visual BOM not found")
        if visual.bom_analysis_id:
            raise ValueError(
                f"Already transferred to BOM analysis {visual.bom_analysis_id} at {visual.transferred_at}"
            )

        board = self.bom.create_board(name=board_name or f"Visual BOM {visual.id}")
        bom = BOMAnalysis(
            id=uuid.uuid4(),
            board_id=board.id,
            analysis_status=BOMAnalysisStatus.imported,
            total_rows=0,
            valid_rows=0,
            invalid_rows=0,
            column_mapping={"source": "visual_bom", "visual_bom_id": str(visual.id)},
            validation_report={"source": "phase4b_visual_bom", "invented_mass": False},
        )
        self.db.add(bom)
        self.db.flush()

        # Group confirmed lines by component to avoid duplicate BOM lines for same component
        grouped: dict[UUID, list[VisualBOMLine]] = defaultdict(list)
        skipped = 0
        for line in visual.lines:
            # Phase 8H: only human-verified identities enter Phase 3 when only_confirmed
            human_ok = line.review_status == "human_reviewed" and line.identification_status == STATUS_IDENTIFIED
            if only_confirmed and not human_ok:
                skipped += 1
                continue
            if line.component_id is None:
                skipped += 1
                continue
            grouped[line.component_id].append(line)

        created = 0
        for component_id, lines in grouped.items():
            # Duplicate prevention within this transfer: one BOM line per component
            component = self.db.get(ElectronicComponent, component_id)
            qty = len(lines)  # distinct detections
            detection_ids = [str(l.detection_id) for l in lines]
            bom_line = BOMLine(
                id=uuid.uuid4(),
                analysis_id=bom.id,
                component_id=component_id,
                row_number=created + 2,
                original_part_number=component.part_number if component else lines[0].part_number,
                normalized_part_number=component.normalized_part_number if component else None,
                manufacturer=lines[0].manufacturer,
                description=f"From Visual BOM detections: {', '.join(detection_ids)}",
                quantity=str(qty),
                quantity_value=float(qty),
                reference_designators=None,
                identification_status=BOMLineIdentificationStatus.identified
                if component
                else BOMLineIdentificationStatus.partially_identified,
                validation_status=BOMLineValidationStatus.valid,
                resolution_notes=f"phase4b_transfer visual_bom={visual.id}",
                candidate_ids=detection_ids,
            )
            self.db.add(bom_line)
            self.db.flush()
            for line in lines:
                line.bom_line_id = bom_line.id
            created += 1

        bom.total_rows = created
        bom.valid_rows = created
        bom.identified_components = created
        visual.bom_analysis_id = bom.id
        visual.transferred_at = _now()
        visual.status = "transferred"
        self.db.commit()

        if auto_analyze and created:
            # Re-run Phase 3 analyze for materials (components already linked)
            bom = self.bom.analyze(bom.id)
        else:
            bom = self.bom.get_analysis(bom.id)

        return {
            "visual_bom_id": str(visual.id),
            "bom_analysis_id": str(bom.id) if bom else None,
            "board_id": str(board.id),
            "bom_lines_created": created,
            "skipped_lines": skipped,
            "traceability": "VisualBOMLine.detection_id → ComponentDetection → OCR/matches/reviews; VisualBOMLine.bom_line_id → BOMLine",
            "note": "No masses invented from images; Phase 3 aggregation uses existing declarations only.",
        }

    def detection_traceability(self, detection_id: UUID) -> dict[str, Any]:
        detection = self.matching.get_detection(detection_id)
        if detection is None:
            raise ValueError("Detection not found")
        visual_lines = list(
            self.db.scalars(
                select(VisualBOMLine).where(VisualBOMLine.detection_id == detection_id)
            ).all()
        )
        return {
            "detection_id": str(detection.id),
            "pcb_analysis_id": str(detection.pcb_analysis_id),
            "detection_class": detection.detection_class,
            "detection_confidence": detection.detection_confidence,
            "identification_status": detection.identification_status,
            "identification_confidence": detection.identification_confidence,
            "match_source": detection.match_source,
            "ocr": [
                {
                    "raw": o.raw_text,
                    "normalized": o.normalized_text,
                    "confidence": o.ocr_confidence,
                    "status": o.recognition_status.value,
                }
                for o in (detection.ocr_results or [])
            ],
            "corrected_ocr": detection.corrected_ocr_text,
            "matches": [
                {
                    "id": str(m.id),
                    "component_id": str(m.component_id) if m.component_id else None,
                    "method": m.matching_method,
                    "score": m.match_score,
                    "uncertainty": m.uncertainty_reason,
                    "selected": m.is_selected,
                }
                for m in (detection.matches or [])
            ],
            "reviews": [
                {
                    "id": str(r.id),
                    "action": r.action,
                    "previous_status": r.previous_status,
                    "new_status": r.new_status,
                    "notes": r.notes,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in (detection.reviews or [])
            ],
            "visual_bom_lines": [
                {
                    "id": str(l.id),
                    "visual_bom_id": str(l.visual_bom_id),
                    "bom_line_id": str(l.bom_line_id) if l.bom_line_id else None,
                    "quantity": l.quantity,
                }
                for l in visual_lines
            ],
            "confidence_dimensions": {
                "detection": detection.detection_confidence,
                "ocr": _primary_ocr(detection)[2],
                "identification": detection.identification_confidence,
                "combined": None,
                "note": "Never fused into a single score",
            },
        }
