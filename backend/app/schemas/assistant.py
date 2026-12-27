"""Assistant API schemas — Phase 6B."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ConversationCreate(BaseModel):
    title: str | None = None
    project_id: UUID | None = None
    bom_analysis_id: UUID | None = None
    visual_bom_id: UUID | None = None
    estimation_run_id: UUID | None = None
    pcb_analysis_id: UUID | None = None


class ConversationContextUpdate(BaseModel):
    bom_analysis_id: UUID | None = None
    visual_bom_id: UUID | None = None
    estimation_run_id: UUID | None = None
    pcb_analysis_id: UUID | None = None


class MessageCreate(BaseModel):
    content: str = Field(min_length=1)
    compare_bom_b_id: UUID | None = None


class MessageRead(BaseModel):
    id: UUID
    role: str
    content: str
    intent: str | None
    evidence: list | None
    tool_calls: list | None
    provider_meta: dict[str, Any] | None
    clarification_needed: bool
    warnings: list | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationSummary(BaseModel):
    id: UUID
    title: str
    status: str
    bom_analysis_id: UUID | None
    visual_bom_id: UUID | None
    estimation_run_id: UUID | None
    pcb_analysis_id: UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ConversationDetail(ConversationSummary):
    context_snapshot: dict[str, Any] | None = None
    messages: list[MessageRead] = []


class ConversationListResponse(BaseModel):
    items: list[ConversationSummary]
    total: int
    limit: int
    offset: int


class CompareRequest(BaseModel):
    bom_a_id: UUID
    bom_b_id: UUID
