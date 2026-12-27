"""MODULE C — Component identification (Phase 2)."""

from app.modules.identification.service import ComponentIdentificationService, IdentifyRequest

__all__ = ["ComponentIdentificationService", "IdentifyRequest", "module_status"]


def module_status() -> dict[str, str]:
    return {"module": "identification", "status": "active", "phase": "2"}
