"""Evidence-grounded assistant API — Phase 6B / 7B auth."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.access import ensure_conversation_access, is_admin
from app.core.deps import CurrentUser, require_permission
from app.db.models import User
from app.db.session import get_db
from app.modules.agent.service import AssistantService
from app.modules.ingestion.bootstrap import ensure_user_project
from app.schemas.assistant import (
    CompareRequest,
    ConversationCreate,
    ConversationContextUpdate,
    ConversationDetail,
    ConversationListResponse,
    ConversationSummary,
    MessageCreate,
    MessageRead,
)

router = APIRouter()


def _detail(conv) -> ConversationDetail:
    return ConversationDetail(
        **ConversationSummary.model_validate(conv).model_dump(),
        context_snapshot=conv.context_snapshot,
        messages=[MessageRead.model_validate(m) for m in sorted(conv.messages or [], key=lambda x: x.created_at)],
    )


@router.get("/capabilities")
def capabilities(
    user: User = Depends(require_permission("assistant.read")),
    db: Session = Depends(get_db),
) -> dict:
    return AssistantService(db).capabilities()


@router.get("/context")
def available_context(
    user: User = Depends(require_permission("assistant.read")),
    db: Session = Depends(get_db),
) -> dict:
    return AssistantService(db).available_context()


@router.post("/conversations", response_model=ConversationDetail, status_code=201)
def create_conversation(
    body: ConversationCreate,
    user: User = Depends(require_permission("assistant.write")),
    db: Session = Depends(get_db),
) -> ConversationDetail:
    service = AssistantService(db)
    project = ensure_user_project(db, user)
    data = body.model_dump()
    data["project_id"] = data.get("project_id") or project.id
    data["owner_user_id"] = user.id
    conv = service.create_conversation(**data)
    full = service.get_conversation(conv.id)
    assert full is not None
    return _detail(full)


@router.get("/conversations", response_model=ConversationListResponse)
def list_conversations(
    user: CurrentUser,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> ConversationListResponse:
    owner = None if is_admin(user) else user.id
    items, total = AssistantService(db).list_conversations(
        owner_user_id=owner,
        limit=limit,
        offset=offset,
    )
    return ConversationListResponse(
        items=[ConversationSummary.model_validate(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    conversation_id: UUID,
    user: CurrentUser,
    db: Session = Depends(get_db),
) -> ConversationDetail:
    ensure_conversation_access(db, user, conversation_id)
    conv = AssistantService(db).get_conversation(conversation_id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return _detail(conv)


@router.patch("/conversations/{conversation_id}/context", response_model=ConversationDetail)
def update_context(
    conversation_id: UUID,
    body: ConversationContextUpdate,
    user: User = Depends(require_permission("assistant.write")),
    db: Session = Depends(get_db),
) -> ConversationDetail:
    ensure_conversation_access(db, user, conversation_id)
    service = AssistantService(db)
    try:
        conv = service.update_context(conversation_id, **body.model_dump(exclude_unset=True), clear_missing=False)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _detail(conv)


@router.post("/conversations/{conversation_id}/messages")
def send_message(
    conversation_id: UUID,
    body: MessageCreate,
    user: User = Depends(require_permission("assistant.write")),
    db: Session = Depends(get_db),
) -> dict:
    ensure_conversation_access(db, user, conversation_id)
    service = AssistantService(db)
    try:
        return service.send_message(
            conversation_id,
            body.content,
            compare_bom_b_id=body.compare_bom_b_id,
        )
    except ValueError as exc:
        status = 404 if "not found" in str(exc).lower() else 400
        raise HTTPException(status_code=status, detail=str(exc)) from exc


@router.get("/conversations/{conversation_id}/messages/{message_id}/evidence")
def message_evidence(
    conversation_id: UUID,
    message_id: UUID,
    user: CurrentUser,
    db: Session = Depends(get_db),
) -> dict:
    ensure_conversation_access(db, user, conversation_id)
    conv = AssistantService(db).get_conversation(conversation_id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    for msg in conv.messages or []:
        if msg.id == message_id:
            return {
                "conversation_id": str(conversation_id),
                "message_id": str(message_id),
                "evidence": msg.evidence or [],
                "warnings": msg.warnings or [],
            }
    raise HTTPException(status_code=404, detail="Message not found")


@router.post("/compare")
def compare_analyses(
    body: CompareRequest,
    user: User = Depends(require_permission("assistant.read")),
    db: Session = Depends(get_db),
) -> dict:
    try:
        return AssistantService(db).compare_analyses(body.bom_a_id, body.bom_b_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
