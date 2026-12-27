"""Project / resource access helpers — Phase 7B.

Isolation is enforced for project-owned resources. Claims of multi-tenant
isolation apply only to paths covered by automated security tests.
"""

from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.roles import UserRole
from app.db.models import (
    Analysis,
    AssistantConversation,
    Board,
    BOMAnalysis,
    GeneratedReport,
    Project,
    ProjectMember,
    UploadedFile,
    User,
    VisualBOM,
)


def is_admin(user: User) -> bool:
    return (user.role or "").upper() == UserRole.ADMIN.value


def user_project_ids(db: Session, user: User) -> set[uuid.UUID]:
    if is_admin(user):
        rows = db.scalars(select(Project.id)).all()
        return set(rows)
    owned = db.scalars(select(Project.id).where(Project.owner_id == user.id)).all()
    member = db.scalars(
        select(ProjectMember.project_id).where(ProjectMember.user_id == user.id)
    ).all()
    return set(owned) | set(member)


def ensure_project_access(db: Session, user: User, project_id: uuid.UUID) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    if is_admin(user):
        return project
    if project.owner_id == user.id:
        return project
    membership = db.scalar(
        select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == user.id,
        )
    )
    if membership is None:
        raise HTTPException(status_code=403, detail="Not authorized for this project")
    return project


def ensure_analysis_access(db: Session, user: User, analysis_id: uuid.UUID) -> Analysis:
    analysis = db.get(Analysis, analysis_id)
    if analysis is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    ensure_project_access(db, user, analysis.project_id)
    return analysis


def ensure_upload_access(db: Session, user: User, file_id: uuid.UUID) -> UploadedFile:
    row = db.get(UploadedFile, file_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Upload not found")
    ensure_analysis_access(db, user, row.analysis_id)
    return row


def ensure_board_access(db: Session, user: User, board_id: uuid.UUID) -> Board:
    board = db.get(Board, board_id)
    if board is None:
        raise HTTPException(status_code=404, detail="Board not found")
    ensure_project_access(db, user, board.project_id)
    return board


def ensure_bom_access(db: Session, user: User, bom_id: uuid.UUID) -> BOMAnalysis:
    bom = db.get(BOMAnalysis, bom_id)
    if bom is None:
        raise HTTPException(status_code=404, detail="BOM analysis not found")
    ensure_board_access(db, user, bom.board_id)
    return bom


def ensure_report_access(db: Session, user: User, report_id: uuid.UUID) -> GeneratedReport:
    report = db.get(GeneratedReport, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    if is_admin(user):
        return report
    if report.created_by_user_id and report.created_by_user_id == user.id:
        return report
    # Fall back to linked BOM project ownership
    if report.bom_analysis_id is not None:
        try:
            ensure_bom_access(db, user, report.bom_analysis_id)
            return report
        except HTTPException:
            pass
    raise HTTPException(status_code=403, detail="Not authorized for this report")


def ensure_conversation_access(
    db: Session, user: User, conversation_id: uuid.UUID
) -> AssistantConversation:
    conv = db.get(AssistantConversation, conversation_id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if is_admin(user):
        return conv
    if conv.owner_user_id and conv.owner_user_id == user.id:
        return conv
    if conv.project_id is not None:
        try:
            ensure_project_access(db, user, conv.project_id)
            return conv
        except HTTPException:
            pass
    raise HTTPException(status_code=403, detail="Not authorized for this conversation")


def accessible_report_filter(db: Session, user: User):
    if is_admin(user):
        return True
    project_ids = user_project_ids(db, user)
    bom_ids = []
    if project_ids:
        boards = db.scalars(select(Board.id).where(Board.project_id.in_(project_ids))).all()
        if boards:
            bom_ids = list(
                db.scalars(select(BOMAnalysis.id).where(BOMAnalysis.board_id.in_(boards))).all()
            )
    clauses = [GeneratedReport.created_by_user_id == user.id]
    if bom_ids:
        clauses.append(GeneratedReport.bom_analysis_id.in_(bom_ids))
    return or_(*clauses)
