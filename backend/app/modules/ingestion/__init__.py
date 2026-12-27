"""MODULE A — Input and ingestion (Phase 1A)."""

from app.modules.ingestion.service import IngestionService

__all__ = ["IngestionService", "module_status"]


def module_status() -> dict[str, str]:
    return {"module": "ingestion", "status": "active", "phase": "1a"}
