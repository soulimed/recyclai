"""MODULE I — Professional reporting and export (Phase 6A)."""

from app.modules.bom.report_schemas import build_report_payload
from app.modules.reporting.service import ReportingService

__all__ = ["build_report_payload", "ReportingService", "module_status"]


def module_status() -> dict[str, str]:
    return {"module": "reporting", "status": "active", "phase": "6a"}
