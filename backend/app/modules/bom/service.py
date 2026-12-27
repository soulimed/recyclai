"""BOM analysis orchestrator — Phase 3."""

from __future__ import annotations

import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings, get_settings
from app.db.models import (
    Analysis,
    AnalysisStatus,
    BOMAnalysis,
    BOMAnalysisStatus,
    BOMLine,
    BOMLineIdentificationStatus,
    BOMLineValidationStatus,
    Board,
    ElectronicComponent,
    FileKind,
    Project,
    UploadStatus,
    UploadedFile,
)
from app.modules.bom.aggregation import aggregate_materials
from app.modules.bom.columns import detect_columns
from app.modules.bom.import_engine import import_bom
from app.modules.bom.report_schemas import build_report_payload
from app.modules.identification.service import ComponentIdentificationService, IdentifyRequest
from app.modules.ingestion.bootstrap import ensure_default_project
from app.modules.ingestion.hashing import sha256_file


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class BOMAnalysisService:
    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.identification = ComponentIdentificationService(db, self.settings)

    def detect_columns(self, headers: list[str]):
        return detect_columns(headers)

    def create_board(
        self,
        *,
        name: str,
        description: str | None = None,
        project_id: UUID | None = None,
    ) -> Board:
        if project_id:
            project = self.db.get(Project, project_id)
            if project is None:
                raise ValueError("Project not found")
        else:
            project = ensure_default_project(self.db)
        board = Board(
            id=uuid.uuid4(),
            name=name.strip() or "Untitled board",
            description=description,
            project_id=project.id,
        )
        self.db.add(board)
        self.db.flush()
        return board

    def import_bom_file(
        self,
        *,
        path: Path,
        original_filename: str,
        board_name: str | None = None,
        board_id: UUID | None = None,
        project_id: UUID | None = None,
        column_mapping: dict[str, str | None] | None = None,
        auto_analyze: bool = False,
    ) -> BOMAnalysis:
        if board_id:
            board = self.db.get(Board, board_id)
            if board is None:
                raise ValueError("Board not found")
        else:
            board = self.create_board(
                name=board_name or Path(original_filename).stem,
                project_id=project_id,
            )

        upload_root = Path(self.settings.upload_dir).resolve()
        upload_root.mkdir(parents=True, exist_ok=True)
        stored_name = f"{uuid.uuid4().hex}_{Path(original_filename).name}"
        dest = upload_root / stored_name
        shutil.copy2(path, dest)
        digest = sha256_file(dest)

        project = ensure_default_project(self.db)
        analysis_shell = Analysis(
            id=uuid.uuid4(),
            project_id=project.id,
            title=f"BOM import {original_filename}",
            status=AnalysisStatus.completed,
            input_type="bom",
        )
        self.db.add(analysis_shell)
        self.db.flush()
        uploaded = UploadedFile(
            id=uuid.uuid4(),
            analysis_id=analysis_shell.id,
            original_filename=original_filename,
            sanitized_filename=stored_name,
            stored_path=str(dest),
            content_type="application/octet-stream",
            detected_content_type="application/octet-stream",
            size_bytes=dest.stat().st_size,
            sha256=digest,
            file_kind=FileKind.excel_bom if dest.suffix.lower() == ".xlsx" else FileKind.csv_bom,
            status=UploadStatus.completed,
        )
        self.db.add(uploaded)
        self.db.flush()

        parsed = import_bom(dest, manual_mapping=column_mapping)
        bom = BOMAnalysis(
            id=uuid.uuid4(),
            board_id=board.id,
            analysis_status=BOMAnalysisStatus.imported,
            source_file_id=uploaded.id,
            total_rows=parsed.validation_report["total_rows"],
            valid_rows=parsed.validation_report["valid_rows"],
            invalid_rows=parsed.validation_report["invalid_rows"],
            column_mapping=parsed.mapping,
            validation_report=parsed.validation_report,
        )
        self.db.add(bom)
        self.db.flush()
        self.create_bom_lines(bom, parsed.rows)
        self.db.commit()

        if auto_analyze:
            return self.analyze(bom.id)
        return self.get_analysis(bom.id)  # type: ignore[return-value]

    def create_bom_lines(self, analysis: BOMAnalysis, rows) -> list[BOMLine]:
        lines: list[BOMLine] = []
        for row in rows:
            status_map = {
                "valid": BOMLineValidationStatus.valid,
                "invalid": BOMLineValidationStatus.invalid,
                "warning": BOMLineValidationStatus.warning,
                "duplicate": BOMLineValidationStatus.duplicate,
            }
            ident = (
                BOMLineIdentificationStatus.invalid
                if row.validation_status == "invalid"
                else BOMLineIdentificationStatus.pending
            )
            line = BOMLine(
                id=uuid.uuid4(),
                analysis_id=analysis.id,
                row_number=row.row_number,
                original_part_number=row.original_part_number,
                normalized_part_number=row.normalized_part_number,
                manufacturer=row.manufacturer,
                description=row.description,
                quantity=row.quantity_raw,
                quantity_value=row.quantity_value,
                reference_designators=row.reference_designators,
                identification_status=ident,
                validation_status=status_map.get(row.validation_status, BOMLineValidationStatus.valid),
                error_message=row.error_message,
            )
            self.db.add(line)
            lines.append(line)
        self.db.flush()
        return lines

    def get_analysis(self, analysis_id: UUID) -> BOMAnalysis | None:
        return self.db.scalar(
            select(BOMAnalysis)
            .where(BOMAnalysis.id == analysis_id)
            .options(
                joinedload(BOMAnalysis.board),
                joinedload(BOMAnalysis.lines).joinedload(BOMLine.component),
                joinedload(BOMAnalysis.source_file),
            )
        )

    def list_analyses(self, *, limit: int = 50, offset: int = 0) -> tuple[list[BOMAnalysis], int]:
        rows = list(
            self.db.scalars(
                select(BOMAnalysis)
                .options(joinedload(BOMAnalysis.board))
                .order_by(BOMAnalysis.created_at.desc())
            ).unique().all()
        )
        return rows[offset : offset + limit], len(rows)

    def resolve_bom_components(self, analysis: BOMAnalysis) -> None:
        """Identify each valid line via Phase 2, caching identical part+mfr lookups."""
        cache: dict[str, Any] = {}
        for line in analysis.lines:
            if line.validation_status == BOMLineValidationStatus.invalid:
                line.identification_status = BOMLineIdentificationStatus.invalid
                continue
            if not line.normalized_part_number and not line.original_part_number:
                line.identification_status = BOMLineIdentificationStatus.invalid
                continue

            key = f"{(line.manufacturer or '').strip().lower()}::{line.normalized_part_number or ''}"
            if key in cache:
                outcome = cache[key]
            else:
                outcome = self.identification.identify_component(
                    IdentifyRequest(
                        manufacturer=line.manufacturer,
                        part_number=line.original_part_number or line.normalized_part_number,
                        register_if_missing=True,
                        attach_synthetic_materials=True,
                    )
                )
                cache[key] = outcome

            status = outcome.status
            if status == "identified" and outcome.component:
                line.component_id = outcome.component.id
                # Partially identified if no materials
                full = self.identification.get_component(outcome.component.id)
                if full and full.materials:
                    line.identification_status = BOMLineIdentificationStatus.identified
                else:
                    line.identification_status = BOMLineIdentificationStatus.partially_identified
                line.candidate_ids = [str(c.id) for c in outcome.candidates]
            elif status == "needs_review" or len(outcome.candidates) > 1:
                line.identification_status = BOMLineIdentificationStatus.ambiguous
                line.candidate_ids = [str(c.id) for c in outcome.candidates]
                line.error_message = (line.error_message or "") + (
                    "; " if line.error_message else ""
                ) + (outcome.message or "Ambiguous component match")
            elif status == "unresolved":
                line.identification_status = BOMLineIdentificationStatus.not_found
                line.error_message = (line.error_message or "") + (
                    "; " if line.error_message else ""
                ) + (outcome.message or "Component not found")
            else:
                line.identification_status = BOMLineIdentificationStatus.not_found
                line.candidate_ids = [str(c.id) for c in outcome.candidates]
        self.db.flush()

    def calculate_analysis_statistics(self, analysis: BOMAnalysis) -> dict[str, Any]:
        lines = analysis.lines
        valid = [l for l in lines if l.validation_status != BOMLineValidationStatus.invalid]
        identified = [
            l
            for l in valid
            if l.identification_status
            in {
                BOMLineIdentificationStatus.identified,
                BOMLineIdentificationStatus.partially_identified,
            }
        ]
        ambiguous = [l for l in valid if l.identification_status == BOMLineIdentificationStatus.ambiguous]
        not_found = [l for l in valid if l.identification_status == BOMLineIdentificationStatus.not_found]
        unique_pn = {l.normalized_part_number for l in valid if l.normalized_part_number}
        total_instances = sum(l.quantity_value or 0 for l in valid)
        return {
            "total_bom_lines": len(lines),
            "valid_lines": len(valid),
            "invalid_lines": len(lines) - len(valid),
            "unique_components": len(unique_pn),
            "total_component_instances": total_instances,
            "identified_components": len(
                [l for l in identified if l.identification_status == BOMLineIdentificationStatus.identified]
            ),
            "partially_identified_components": len(
                [
                    l
                    for l in identified
                    if l.identification_status == BOMLineIdentificationStatus.partially_identified
                ]
            ),
            "unidentified_components": len(not_found),
            "ambiguous_matches": len(ambiguous),
        }

    def generate_analysis_summary(
        self, analysis: BOMAnalysis, component_stats: dict[str, Any], materials: dict[str, Any]
    ) -> dict[str, Any]:
        return {
            "component_summary": component_stats,
            "material_summary": {
                "unique_materials": materials.get("unique_materials", 0),
                "crm_materials": materials.get("crm_materials", 0),
                "srm_materials": materials.get("srm_materials", 0),
                "precious_materials": materials.get("precious_materials", 0),
                "declared_quantities": materials.get("materials_with_declared_mass", 0),
                "estimated_quantities": materials.get("materials_with_estimated_mass", 0),
                "unknown_quantities": materials.get("materials_with_unknown_quantity", 0),
            },
            "traceability": "BOM Analysis → BOM Line → Component → Material → Evidence Source",
            "analysis_status": analysis.analysis_status.value,
            "board_id": str(analysis.board_id),
            "analysis_id": str(analysis.id),
        }

    def analyze(self, analysis_id: UUID) -> BOMAnalysis:
        analysis = self.get_analysis(analysis_id)
        if analysis is None:
            raise ValueError("BOM analysis not found")
        analysis.analysis_status = BOMAnalysisStatus.analyzing
        self.db.commit()

        analysis = self.get_analysis(analysis_id)
        assert analysis is not None
        self.resolve_bom_components(analysis)
        materials = aggregate_materials(self.db, list(analysis.lines))
        stats = self.calculate_analysis_statistics(analysis)
        analysis.identified_components = stats["identified_components"] + stats[
            "partially_identified_components"
        ]
        analysis.unidentified_components = stats["unidentified_components"] + stats["ambiguous_matches"]
        analysis.valid_rows = stats["valid_lines"]
        analysis.invalid_rows = stats["invalid_lines"]
        analysis.total_rows = stats["total_bom_lines"]

        if stats["ambiguous_matches"] or stats["unidentified_components"] or stats["invalid_lines"]:
            if analysis.identified_components > 0:
                analysis.analysis_status = BOMAnalysisStatus.partial
            elif stats["ambiguous_matches"]:
                analysis.analysis_status = BOMAnalysisStatus.needs_review
            else:
                analysis.analysis_status = BOMAnalysisStatus.partial
        else:
            analysis.analysis_status = BOMAnalysisStatus.completed

        summary = self.generate_analysis_summary(analysis, stats, materials)
        analysis.summary_snapshot = summary
        analysis.materials_snapshot = materials
        analysis.report_payload = build_report_payload(
            analysis, list(analysis.lines), summary=summary, materials=materials
        )
        analysis.completed_at = _now()
        self.db.commit()
        return self.get_analysis(analysis_id)  # type: ignore[return-value]

    def resolve_line(
        self,
        analysis_id: UUID,
        *,
        line_id: UUID,
        component_id: UUID | None = None,
        action: str = "select_candidate",
        notes: str | None = None,
    ) -> BOMLine:
        analysis = self.get_analysis(analysis_id)
        if analysis is None:
            raise ValueError("BOM analysis not found")
        line = next((l for l in analysis.lines if l.id == line_id), None)
        if line is None:
            raise ValueError("BOM line not found")

        if action == "select_candidate" and component_id:
            component = self.db.get(ElectronicComponent, component_id)
            if component is None:
                raise ValueError("Component not found")
            line.component_id = component_id
            full = self.identification.get_component(component_id)
            if full and full.materials:
                line.identification_status = BOMLineIdentificationStatus.identified
            else:
                line.identification_status = BOMLineIdentificationStatus.partially_identified
            line.resolution_notes = notes
        elif action == "mark_not_found":
            line.identification_status = BOMLineIdentificationStatus.not_found
            line.component_id = None
            line.resolution_notes = notes
        else:
            raise ValueError("Unsupported resolve action")

        # Refresh aggregates after manual resolution
        materials = aggregate_materials(self.db, list(analysis.lines))
        stats = self.calculate_analysis_statistics(analysis)
        analysis.identified_components = stats["identified_components"] + stats[
            "partially_identified_components"
        ]
        analysis.unidentified_components = stats["unidentified_components"] + stats["ambiguous_matches"]
        summary = self.generate_analysis_summary(analysis, stats, materials)
        analysis.summary_snapshot = summary
        analysis.materials_snapshot = materials
        analysis.report_payload = build_report_payload(
            analysis, list(analysis.lines), summary=summary, materials=materials
        )
        if analysis.identified_components and (
            analysis.unidentified_components or analysis.invalid_rows
        ):
            analysis.analysis_status = BOMAnalysisStatus.partial
        elif not analysis.unidentified_components and not analysis.invalid_rows:
            analysis.analysis_status = BOMAnalysisStatus.completed
        self.db.commit()
        return line
