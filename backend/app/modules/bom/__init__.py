"""MODULE — BOM analysis engine (Phase 3)."""

from app.modules.bom.service import BOMAnalysisService

__all__ = ["BOMAnalysisService", "module_status"]


def module_status() -> dict[str, str]:
    return {"module": "bom", "status": "active", "phase": "3"}
