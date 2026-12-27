"""Project endpoints — Phase 7B persistence + access control."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.access import ensure_project_access, user_project_ids
from app.core.deps import CurrentUser, require_permission
from app.db.models import Project, User
from app.db.session import get_db
from app.schemas.project import ProjectCreate, ProjectRead

router = APIRouter()


@router.get("", response_model=list[ProjectRead])
def list_projects(user: CurrentUser, db: Session = Depends(get_db)) -> list[ProjectRead]:
    ids = user_project_ids(db, user)
    if not ids:
        return []
    rows = db.scalars(select(Project).where(Project.id.in_(ids)).order_by(Project.name)).all()
    return [ProjectRead.model_validate(r) for r in rows]


@router.post("", response_model=ProjectRead, status_code=201)
def create_project(
    payload: ProjectCreate,
    user: User = Depends(require_permission("project.write")),
    db: Session = Depends(get_db),
) -> ProjectRead:
    project = Project(
        id=uuid.uuid4(),
        name=payload.name.strip(),
        description=payload.description,
        owner_id=user.id,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return ProjectRead.model_validate(project)


@router.get("/{project_id}", response_model=ProjectRead)
def get_project(
    project_id: uuid.UUID,
    user: CurrentUser,
    db: Session = Depends(get_db),
) -> ProjectRead:
    project = ensure_project_access(db, user, project_id)
    return ProjectRead.model_validate(project)
