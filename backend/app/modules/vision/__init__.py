"""MODULE B — PCB computer vision (Phase 4A)."""

from app.modules.vision.service import VisionAnalysisService

__all__ = ["VisionAnalysisService", "module_status"]


def module_status() -> dict[str, str]:
    return {"module": "vision", "status": "active", "phase": "4b"}
