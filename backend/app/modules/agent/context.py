"""Conversation / analysis context resolution."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from app.db.models import AssistantConversation


@dataclass
class AssistantContext:
    conversation_id: UUID | None = None
    project_id: UUID | None = None
    bom_analysis_id: UUID | None = None
    visual_bom_id: UUID | None = None
    estimation_run_id: UUID | None = None
    pcb_analysis_id: UUID | None = None
    compare_bom_b_id: UUID | None = None
    extras: dict[str, Any] = field(default_factory=dict)

    @property
    def has_bom(self) -> bool:
        return self.bom_analysis_id is not None

    @property
    def has_estimation(self) -> bool:
        return self.estimation_run_id is not None

    @property
    def has_visual(self) -> bool:
        return self.visual_bom_id is not None or self.pcb_analysis_id is not None

    def to_dict(self) -> dict[str, Any]:
        return {
            "conversation_id": str(self.conversation_id) if self.conversation_id else None,
            "project_id": str(self.project_id) if self.project_id else None,
            "bom_analysis_id": str(self.bom_analysis_id) if self.bom_analysis_id else None,
            "visual_bom_id": str(self.visual_bom_id) if self.visual_bom_id else None,
            "estimation_run_id": str(self.estimation_run_id) if self.estimation_run_id else None,
            "pcb_analysis_id": str(self.pcb_analysis_id) if self.pcb_analysis_id else None,
            "compare_bom_b_id": str(self.compare_bom_b_id) if self.compare_bom_b_id else None,
        }


def context_from_conversation(conv: AssistantConversation, *, compare_bom_b_id: UUID | None = None) -> AssistantContext:
    return AssistantContext(
        conversation_id=conv.id,
        project_id=conv.project_id,
        bom_analysis_id=conv.bom_analysis_id,
        visual_bom_id=conv.visual_bom_id,
        estimation_run_id=conv.estimation_run_id,
        pcb_analysis_id=conv.pcb_analysis_id,
        compare_bom_b_id=compare_bom_b_id,
    )
