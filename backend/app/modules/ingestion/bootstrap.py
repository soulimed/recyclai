"""Ensure a default project exists for analyses (Phase 1A / 7B)."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Project, User

DEFAULT_USER_EMAIL = "system@recyclai.local"
DEFAULT_PROJECT_NAME = "Default RECYCLAI Project"


def ensure_default_project(db: Session) -> Project:
    """Legacy helper for unauthenticated service-layer tests.

    Creates an inactive system user without a login password when needed.
    Prefer ensure_user_project for authenticated API flows.
    """
    user = db.scalar(select(User).where(User.email == DEFAULT_USER_EMAIL))
    if user is None:
        user = User(
            id=uuid.uuid4(),
            email=DEFAULT_USER_EMAIL,
            full_name="RECYCLAI System",
            is_active=False,
            password_hash=None,
            role="ADMIN",
        )
        db.add(user)
        db.flush()

    project = db.scalar(
        select(Project).where(Project.owner_id == user.id, Project.name == DEFAULT_PROJECT_NAME)
    )
    if project is None:
        project = Project(
            id=uuid.uuid4(),
            name=DEFAULT_PROJECT_NAME,
            description="Auto-created project for Phase 1A analyses",
            owner_id=user.id,
        )
        db.add(project)
        db.flush()
    return project


def ensure_user_project(db: Session, user: User, name: str | None = None) -> Project:
    """Return (or create) the personal default project for a login-capable user."""
    project_name = name or f"{user.email} workspace"
    project = db.scalar(
        select(Project).where(Project.owner_id == user.id).order_by(Project.created_at.asc())
    )
    if project is None:
        project = Project(
            id=uuid.uuid4(),
            name=project_name[:255],
            description="Personal workspace",
            owner_id=user.id,
        )
        db.add(project)
        db.commit()
        db.refresh(project)
    return project
