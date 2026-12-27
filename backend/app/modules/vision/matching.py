"""Detection → Phase 2 component matching (Phase 4B).

Keeps detection / OCR / identification confidences separate.
Never invents manufacturers, specs, or datasheets.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, joinedload

from app.db.models import ComponentDetection, ElectronicComponent, OCRResult, VisionComponentMatch
from app.modules.identification.normalize import normalize_manufacturer, normalize_part_number
from app.modules.identification.service import ComponentIdentificationService, IdentifyRequest
from app.modules.vision.ocr import normalize_marking_text

STATUS_DETECTED = "DETECTED"
STATUS_OCR_AVAILABLE = "OCR_AVAILABLE"
STATUS_CANDIDATE = "IDENTIFICATION_CANDIDATE"
STATUS_IDENTIFIED = "IDENTIFIED"
STATUS_AMBIGUOUS = "AMBIGUOUS"
STATUS_UNIDENTIFIED = "UNIDENTIFIED"
STATUS_REQUIRES_REVIEW = "REQUIRES_REVIEW"


@dataclass
class MatchCandidate:
    component_id: UUID
    manufacturer_name: str | None
    part_number: str
    matching_method: str
    match_score: float
    evidence: dict[str, Any]
    uncertainty_reason: str | None


def _primary_ocr(detection: ComponentDetection) -> tuple[str | None, str | None, float | None, str | None]:
    """Return raw, effective normalized (corrected preferred), ocr confidence, original normalized."""
    ocrs = list(detection.ocr_results or [])
    best: OCRResult | None = None
    for row in ocrs:
        if best is None or (row.ocr_confidence or 0) > (best.ocr_confidence or 0):
            best = row
    raw = best.raw_text if best else None
    original_norm = best.normalized_text if best else normalize_marking_text(raw)
    if detection.corrected_ocr_text:
        effective = normalize_marking_text(detection.corrected_ocr_text) or detection.corrected_ocr_text.strip().upper()
    else:
        effective = original_norm
    conf = best.ocr_confidence if best else None
    return raw, effective, conf, original_norm


class VisionMatchingService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.identification = ComponentIdentificationService(db)

    def get_detection(self, detection_id: UUID) -> ComponentDetection | None:
        return self.db.scalar(
            select(ComponentDetection)
            .where(ComponentDetection.id == detection_id)
            .options(
                joinedload(ComponentDetection.ocr_results),
                joinedload(ComponentDetection.matches).joinedload(VisionComponentMatch.component),
                joinedload(ComponentDetection.reviews),
                joinedload(ComponentDetection.selected_component),
            )
        )

    def associate_detection(self, detection_id: UUID, *, clear_existing: bool = True) -> ComponentDetection:
        detection = self.get_detection(detection_id)
        if detection is None:
            raise ValueError("Detection not found")

        # Preserve human confirmation
        if detection.match_source == "human_reviewed" and detection.identification_status == STATUS_IDENTIFIED:
            return detection

        raw, effective, ocr_conf, _original = _primary_ocr(detection)
        if clear_existing:
            self.db.execute(
                delete(VisionComponentMatch).where(VisionComponentMatch.detection_id == detection.id)
            )
            self.db.flush()

        if not effective:
            detection.identification_status = STATUS_DETECTED if not raw else STATUS_OCR_AVAILABLE
            detection.identification_confidence = None
            detection.selected_component_id = None
            detection.match_source = None
            self.db.commit()
            return self.get_detection(detection_id)  # type: ignore[return-value]

        candidates = self._find_candidates(effective, ocr_conf=ocr_conf, raw_ocr=raw)
        for rank, cand in enumerate(candidates, start=1):
            self.db.add(
                VisionComponentMatch(
                    id=uuid.uuid4(),
                    detection_id=detection.id,
                    component_id=cand.component_id,
                    rank=rank,
                    matching_method=cand.matching_method,
                    match_score=cand.match_score,
                    manufacturer_name=cand.manufacturer_name,
                    part_number=cand.part_number,
                    evidence=cand.evidence,
                    uncertainty_reason=cand.uncertainty_reason,
                    is_selected=False,
                )
            )

        # Phase 8H: OCR / datasheet / manufacturer matches are supporting evidence only.
        # Never set IDENTIFIED here — only explicit human review may do that.
        if not candidates:
            detection.identification_status = STATUS_UNIDENTIFIED
            detection.identification_confidence = None
            detection.selected_component_id = None
            detection.match_source = None
        elif len(candidates) == 1 and candidates[0].match_score >= 1.0 and candidates[0].matching_method == "exact_part_number":
            cand = candidates[0]
            detection.identification_status = STATUS_REQUIRES_REVIEW
            detection.identification_confidence = cand.match_score
            detection.selected_component_id = None  # propose via matches; human must confirm
            detection.match_source = "ocr_exact_pending_review"
            # Pre-select the proposed match row for UI, but do not mark detection IDENTIFIED
            self.db.flush()
            match_row = self.db.scalar(
                select(VisionComponentMatch).where(
                    VisionComponentMatch.detection_id == detection.id,
                    VisionComponentMatch.component_id == cand.component_id,
                )
            )
            if match_row:
                match_row.is_selected = True
        elif len(candidates) == 1:
            detection.identification_status = STATUS_CANDIDATE
            detection.identification_confidence = candidates[0].match_score
            detection.selected_component_id = None
            detection.match_source = None
        else:
            detection.identification_status = STATUS_AMBIGUOUS
            detection.identification_confidence = max(c.match_score for c in candidates)
            detection.selected_component_id = None
            detection.match_source = None

        self.db.flush()
        # Auto-associate never leaves detection as IDENTIFIED
        if detection.identification_status == STATUS_IDENTIFIED and detection.match_source != "human_reviewed":
            detection.identification_status = STATUS_REQUIRES_REVIEW
            detection.selected_component_id = None
            detection.match_source = "ocr_exact_pending_review"
            self.db.flush()
        self.db.commit()
        return self.get_detection(detection_id)  # type: ignore[return-value]

    def associate_analysis(self, pcb_analysis_id: UUID) -> dict[str, Any]:
        detections = list(
            self.db.scalars(
                select(ComponentDetection).where(ComponentDetection.pcb_analysis_id == pcb_analysis_id)
            ).all()
        )
        results = []
        for det in detections:
            updated = self.associate_detection(det.id)
            results.append(
                {
                    "detection_id": str(updated.id),
                    "identification_status": updated.identification_status,
                    "match_count": len(updated.matches or []),
                }
            )
        return {"pcb_analysis_id": str(pcb_analysis_id), "processed": len(results), "results": results}

    def _find_candidates(
        self,
        normalized_text: str,
        *,
        ocr_conf: float | None,
        raw_ocr: str | None,
    ) -> list[MatchCandidate]:
        needle = normalize_part_number(normalized_text)
        if not needle:
            return []

        seen: set[UUID] = set()
        out: list[MatchCandidate] = []

        # 1) Exact part number
        exact_rows = list(
            self.db.scalars(
                select(ElectronicComponent)
                .where(ElectronicComponent.normalized_part_number == needle)
                .options(joinedload(ElectronicComponent.manufacturer))
            ).unique().all()
        )
        for row in exact_rows:
            seen.add(row.id)
            out.append(
                MatchCandidate(
                    component_id=row.id,
                    manufacturer_name=row.manufacturer.name if row.manufacturer else None,
                    part_number=row.part_number,
                    matching_method="exact_part_number",
                    match_score=1.0,
                    evidence={
                        "ocr_normalized": normalized_text,
                        "ocr_raw": raw_ocr,
                        "ocr_confidence": ocr_conf,
                        "component_normalized": row.normalized_part_number,
                        "detection_confidence_not_combined": True,
                    },
                    uncertainty_reason=None if (ocr_conf or 0) >= 0.75 else "Exact PN match but OCR confidence is low",
                )
            )

        # 2) Manufacturer-aware identify (Phase 2) — only uses OCR as part_number; does not invent mfr
        identify = self.identification.identify_component(
            IdentifyRequest(
                part_number=normalized_text,
                register_if_missing=False,
                attach_synthetic_materials=False,
            )
        )
        for cand in identify.candidates:
            if cand.id in seen:
                continue
            seen.add(cand.id)
            score = 0.85 if cand.normalized_part_number == needle else 0.7
            out.append(
                MatchCandidate(
                    component_id=cand.id,
                    manufacturer_name=cand.manufacturer.name if cand.manufacturer else None,
                    part_number=cand.part_number,
                    matching_method="phase2_identify",
                    match_score=score,
                    evidence={
                        "ocr_normalized": normalized_text,
                        "identify_status": identify.status,
                        "provider_notes": identify.provider_notes,
                        "ocr_confidence": ocr_conf,
                    },
                    uncertainty_reason=identify.message or "Returned by Phase 2 identify; not auto-confirmed",
                )
            )

        # 3) Alias / markings / partial search via Phase 2 search
        rows, _ = self.identification.search_component(q=normalized_text, limit=10)
        for row in rows:
            if row.id in seen:
                continue
            seen.add(row.id)
            method = "markings_or_alias"
            score = 0.65
            if row.normalized_part_number and (
                needle in row.normalized_part_number or row.normalized_part_number in needle
            ):
                method = "partial_part_number"
                score = 0.6 if abs(len(row.normalized_part_number) - len(needle)) > 2 else 0.75
            out.append(
                MatchCandidate(
                    component_id=row.id,
                    manufacturer_name=row.manufacturer.name if row.manufacturer else None,
                    part_number=row.part_number,
                    matching_method=method,
                    match_score=score,
                    evidence={
                        "ocr_normalized": normalized_text,
                        "component_normalized": row.normalized_part_number,
                        "markings": row.markings,
                        "ocr_confidence": ocr_conf,
                    },
                    uncertainty_reason="Partial/alias match — requires human review",
                )
            )

        # Manufacturer-specific: if OCR contains a known alias token + remainder as PN
        for mfr_alias, mfr_norm in (
            ("TI", "texas instruments"),
            ("ST", "stmicroelectronics"),
            ("ADI", "analog devices"),
        ):
            if normalized_text.upper().startswith(mfr_alias) and len(normalized_text) > len(mfr_alias) + 2:
                pn = normalize_part_number(normalized_text[len(mfr_alias) :])
                if not pn:
                    continue
                mfr_rows, _ = self.identification.search_component(
                    manufacturer=mfr_norm, part_number=pn, limit=5
                )
                for row in mfr_rows:
                    if row.id in seen:
                        continue
                    seen.add(row.id)
                    out.append(
                        MatchCandidate(
                            component_id=row.id,
                            manufacturer_name=row.manufacturer.name if row.manufacturer else None,
                            part_number=row.part_number,
                            matching_method="manufacturer_prefix",
                            match_score=0.8,
                            evidence={
                                "ocr_normalized": normalized_text,
                                "inferred_prefix": mfr_alias,
                                "note": "Prefix heuristic only — manufacturer not invented beyond alias table",
                                "ocr_confidence": ocr_conf,
                            },
                            uncertainty_reason="Manufacturer inferred from OCR prefix alias; confirm manually",
                        )
                    )

        out.sort(key=lambda c: (-c.match_score, c.part_number))
        return out[:10]


def is_human_verified_identity(detection: ComponentDetection) -> bool:
    """True only when an explicit human confirmation set IDENTIFIED."""
    return (
        detection.identification_status == STATUS_IDENTIFIED
        and detection.match_source == "human_reviewed"
        and detection.selected_component_id is not None
    )
