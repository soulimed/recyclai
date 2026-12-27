"""Conversation persistence and assistant entrypoints."""

from __future__ import annotations

import uuid
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.models import AssistantConversation, AssistantMessage
from app.modules.agent.context import AssistantContext, context_from_conversation
from app.modules.agent.orchestration import AssistantOrchestrator
from app.modules.agent.providers.registry import provider_status
from app.modules.agent.tools import AssistantTools
from app.modules.ingestion.bootstrap import ensure_default_project


class AssistantService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.orchestrator = AssistantOrchestrator(db)

    def capabilities(self) -> dict[str, Any]:
        return {
            "intents": [
                "MATERIAL_LOOKUP",
                "COMPONENT_LOOKUP",
                "BOM_ANALYSIS",
                "MATERIAL_INVENTORY",
                "CRM_SRM_ANALYSIS",
                "VISUAL_ANALYSIS",
                "EVIDENCE_LOOKUP",
                "ESTIMATION_EXPLANATION",
                "COVERAGE_ANALYSIS",
                "BOM_COMPARISON",
                "REPORT_EXPLANATION",
                "GENERAL_PROJECT_QUESTION",
            ],
            "tools": sorted(AssistantTools(self.db).registry().keys()),
            "provider": provider_status(),
            "read_only": True,
            "writes_require_confirmation": True,
            "suggested_questions": [
                "Which CRM materials are present in this estimation run?",
                "Which components have no verified composition?",
                "Why is gold classified as precious?",
                "Show the sources supporting the copper quantity.",
                "What prevents this analysis from being considered complete?",
                "Compare these two BOM material inventories.",
            ],
        }

    def available_context(self) -> dict[str, Any]:
        return AssistantTools(self.db).list_analysis_context()["data"]

    def create_conversation(
        self,
        *,
        title: str | None = None,
        project_id: UUID | None = None,
        owner_user_id: UUID | None = None,
        bom_analysis_id: UUID | None = None,
        visual_bom_id: UUID | None = None,
        estimation_run_id: UUID | None = None,
        pcb_analysis_id: UUID | None = None,
    ) -> AssistantConversation:
        if project_id is None:
            project_id = ensure_default_project(self.db).id
        conv = AssistantConversation(
            id=uuid.uuid4(),
            project_id=project_id,
            owner_user_id=owner_user_id,
            title=(title or "Assistant conversation").strip() or "Assistant conversation",
            bom_analysis_id=bom_analysis_id,
            visual_bom_id=visual_bom_id,
            estimation_run_id=estimation_run_id,
            pcb_analysis_id=pcb_analysis_id,
            status="active",
            context_snapshot={
                "bom_analysis_id": str(bom_analysis_id) if bom_analysis_id else None,
                "visual_bom_id": str(visual_bom_id) if visual_bom_id else None,
                "estimation_run_id": str(estimation_run_id) if estimation_run_id else None,
                "pcb_analysis_id": str(pcb_analysis_id) if pcb_analysis_id else None,
            },
        )
        self.db.add(conv)
        self.db.commit()
        return conv

    def list_conversations(
        self,
        *,
        owner_user_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[AssistantConversation], int]:
        stmt = select(AssistantConversation).order_by(AssistantConversation.created_at.desc())
        if owner_user_id is not None:
            stmt = stmt.where(AssistantConversation.owner_user_id == owner_user_id)
        rows = list(self.db.scalars(stmt).all())
        return rows[offset : offset + limit], len(rows)

    def get_conversation(self, conversation_id: UUID) -> AssistantConversation | None:
        return self.db.scalars(
            select(AssistantConversation)
            .where(AssistantConversation.id == conversation_id)
            .options(joinedload(AssistantConversation.messages))
        ).unique().first()

    def update_context(self, conversation_id: UUID, **fields: Any) -> AssistantConversation:
        conv = self.get_conversation(conversation_id)
        if conv is None:
            raise ValueError("Conversation not found")
        allowed = {"bom_analysis_id", "visual_bom_id", "estimation_run_id", "pcb_analysis_id"}
        for key, value in fields.items():
            if key in allowed:
                setattr(conv, key, value)
        conv.context_snapshot = {
            "bom_analysis_id": str(conv.bom_analysis_id) if conv.bom_analysis_id else None,
            "visual_bom_id": str(conv.visual_bom_id) if conv.visual_bom_id else None,
            "estimation_run_id": str(conv.estimation_run_id) if conv.estimation_run_id else None,
            "pcb_analysis_id": str(conv.pcb_analysis_id) if conv.pcb_analysis_id else None,
        }
        self.db.commit()
        return self.get_conversation(conversation_id)  # type: ignore[return-value]

    def send_message(
        self,
        conversation_id: UUID,
        content: str,
        *,
        compare_bom_b_id: UUID | None = None,
    ) -> dict[str, Any]:
        conv = self.get_conversation(conversation_id)
        if conv is None:
            raise ValueError("Conversation not found")
        text = (content or "").strip()
        if not text:
            raise ValueError("Message content is required")

        user_msg = AssistantMessage(
            id=uuid.uuid4(),
            conversation_id=conv.id,
            role="user",
            content=text,
        )
        self.db.add(user_msg)
        self.db.flush()

        ctx = context_from_conversation(conv, compare_bom_b_id=compare_bom_b_id)
        result = self.orchestrator.handle(question=text, ctx=ctx)

        assistant_msg = AssistantMessage(
            id=uuid.uuid4(),
            conversation_id=conv.id,
            role="assistant",
            content=result["answer"],
            intent=result.get("intent"),
            evidence=result.get("evidence"),
            tool_calls=result.get("tool_calls"),
            provider_meta=result.get("provider_meta"),
            clarification_needed=bool(result.get("clarification_needed")),
            warnings=result.get("warnings"),
        )
        self.db.add(assistant_msg)
        self.db.commit()

        return {
            "conversation_id": str(conv.id),
            "user_message_id": str(user_msg.id),
            "assistant_message_id": str(assistant_msg.id),
            **result,
        }

    def compare_analyses(self, bom_a_id: UUID, bom_b_id: UUID) -> dict[str, Any]:
        tools = AssistantTools(self.db)
        return tools.compare_bom_analyses(str(bom_a_id), str(bom_b_id))
