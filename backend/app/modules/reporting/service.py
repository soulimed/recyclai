"""Phase 6A reporting orchestrator — preview, generate, history, download."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import GeneratedReport
from app.modules.reporting.assembly import ReportAssembler
from app.modules.reporting.excel_export import build_xlsx_bytes
from app.modules.reporting.pdf_export import build_pdf_bytes
from app.modules.reporting.schemas import SCHEMA_VERSION
from app.modules.reporting.storage import ReportFileStorage

CONTENT_TYPES = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
    "json": "application/json",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ReportingService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.assembler = ReportAssembler(db)
        self.storage = ReportFileStorage()

    def preview(
        self,
        *,
        report_type: str,
        bom_analysis_id: UUID | None = None,
        visual_bom_id: UUID | None = None,
        pcb_analysis_id: UUID | None = None,
        estimation_run_id: UUID | None = None,
        title: str | None = None,
    ) -> dict[str, Any]:
        return self.assembler.build(
            report_type=report_type,
            bom_analysis_id=bom_analysis_id,
            visual_bom_id=visual_bom_id,
            pcb_analysis_id=pcb_analysis_id,
            estimation_run_id=estimation_run_id,
            title=title,
        )

    def generate(
        self,
        *,
        report_type: str,
        format: str,
        bom_analysis_id: UUID | None = None,
        visual_bom_id: UUID | None = None,
        pcb_analysis_id: UUID | None = None,
        estimation_run_id: UUID | None = None,
        title: str | None = None,
        created_by_user_id: UUID | None = None,
    ) -> GeneratedReport:
        fmt = format.lower().strip()
        if fmt not in {"xlsx", "pdf", "json"}:
            raise ValueError("format must be xlsx, pdf, or json")
        rtype = report_type.lower().strip()
        if rtype not in {"bom_analysis", "visual_pcb", "material_inventory", "comprehensive"}:
            raise ValueError("Unsupported report_type")

        report_id = uuid.uuid4()
        row = GeneratedReport(
            id=report_id,
            report_type=rtype,
            format=fmt,
            schema_version=SCHEMA_VERSION,
            status="pending",
            bom_analysis_id=bom_analysis_id,
            visual_bom_id=visual_bom_id,
            pcb_analysis_id=pcb_analysis_id,
            estimation_run_id=estimation_run_id,
            title=title or f"RECYCLAI {rtype} report",
            created_by_user_id=created_by_user_id,
        )
        self.db.add(row)
        self.db.flush()

        try:
            payload = self.assembler.build(
                report_type=rtype,
                bom_analysis_id=bom_analysis_id,
                visual_bom_id=visual_bom_id,
                pcb_analysis_id=pcb_analysis_id,
                estimation_run_id=estimation_run_id,
                title=row.title,
            )
            if fmt == "xlsx":
                data = build_xlsx_bytes(payload)
                ext = ".xlsx"
            elif fmt == "pdf":
                data = build_pdf_bytes(payload)
                ext = ".pdf"
            else:
                import json

                data = json.dumps(payload, indent=2, default=str).encode("utf-8")
                ext = ".json"

            path = self.storage.path_for(report_id, ext)
            self.storage.write_bytes(path, data)
            row.stored_path = self.storage.relative_path(path)
            row.file_name = f"{rtype}_{report_id.hex[:8]}{ext}"
            row.content_type = CONTENT_TYPES[fmt]
            row.file_size_bytes = len(data)
            row.payload_snapshot = payload
            row.warnings = payload.get("warnings") or []
            row.status = "completed"
            row.generated_at = _now()
            self.db.commit()
            return row
        except Exception as exc:  # noqa: BLE001 — persist failure state
            row.status = "failed"
            row.error_message = str(exc)
            row.generated_at = _now()
            self.db.commit()
            raise

    def list_reports(
        self,
        *,
        report_type: str | None = None,
        bom_analysis_id: UUID | None = None,
        created_by_user_id: UUID | None = None,
        access_filter=None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[GeneratedReport], int]:
        stmt = select(GeneratedReport).order_by(GeneratedReport.created_at.desc())
        if report_type:
            stmt = stmt.where(GeneratedReport.report_type == report_type)
        if bom_analysis_id:
            stmt = stmt.where(GeneratedReport.bom_analysis_id == bom_analysis_id)
        if created_by_user_id is not None:
            stmt = stmt.where(GeneratedReport.created_by_user_id == created_by_user_id)
        if access_filter is not None and access_filter is not True:
            stmt = stmt.where(access_filter)
        rows = list(self.db.scalars(stmt).all())
        return rows[offset : offset + limit], len(rows)

    def get_report(self, report_id: UUID) -> GeneratedReport | None:
        return self.db.get(GeneratedReport, report_id)

    def resolve_file(self, report: GeneratedReport) -> tuple[bytes, str, str]:
        if report.status != "completed" or not report.stored_path:
            raise ValueError("Report file not available")
        path = self.storage.absolute_from_relative(report.stored_path)
        if not path.is_file():
            raise ValueError("Report file missing on disk")
        return (
            path.read_bytes(),
            report.file_name or path.name,
            report.content_type or "application/octet-stream",
        )
