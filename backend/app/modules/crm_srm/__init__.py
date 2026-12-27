"""MODULE E — CRM/SRM knowledge engine (Phase 1B)."""

from app.modules.crm_srm.knowledge_interface import MaterialKnowledgeInterface
from app.modules.crm_srm.material_classification_service import MaterialClassificationService

__all__ = [
    "MaterialClassificationService",
    "MaterialKnowledgeInterface",
    "module_status",
]


def module_status() -> dict[str, str]:
    return {"module": "crm_srm", "status": "active", "phase": "1b"}
