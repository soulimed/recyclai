"""MODULE H — Evidence-grounded AI assistant (Phase 6B)."""

from app.modules.agent.service import AssistantService

__all__ = ["AssistantService", "module_status"]


def module_status() -> dict[str, str]:
    return {"module": "agent", "status": "active", "phase": "6b"}
