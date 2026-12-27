"""Authentication and user administration — Phase 7B."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.roles import UserRole
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    refresh_expiry,
    validate_password_strength,
    verify_password,
)
from app.db.models import AuthSession, Project, ProjectMember, User
from app.modules.ingestion.bootstrap import ensure_user_project


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def user_count(self) -> int:
        return int(self.db.scalar(select(func.count()).select_from(User).where(User.password_hash.is_not(None))) or 0)

    def bootstrap_admin(
        self,
        *,
        email: str,
        password: str,
        full_name: str | None = None,
    ) -> tuple[User, str, str]:
        if self.user_count() > 0:
            raise ValueError("Bootstrap disabled: users already exist")
        errors = validate_password_strength(password)
        if errors:
            raise ValueError("; ".join(errors))
        user = self._create_user(
            email=email,
            password=password,
            full_name=full_name,
            role=UserRole.ADMIN.value,
            is_active=True,
        )
        ensure_user_project(self.db, user)
        access, refresh = self._issue_tokens(user)
        return user, access, refresh

    def login(self, *, email: str, password: str, user_agent: str | None = None) -> tuple[User, str, str]:
        user = self.db.scalar(select(User).where(User.email == email.strip().lower()))
        if user is None or not user.password_hash:
            raise ValueError("Invalid email or password")
        if not user.is_active:
            raise ValueError("Account disabled")
        if not verify_password(password, user.password_hash):
            raise ValueError("Invalid email or password")
        access, refresh = self._issue_tokens(user, user_agent=user_agent)
        return user, access, refresh

    def refresh(self, refresh_token: str) -> tuple[User, str, str]:
        token_hash = hash_refresh_token(refresh_token)
        session = self.db.scalar(
            select(AuthSession).where(AuthSession.refresh_token_hash == token_hash)
        )
        if session is None or session.revoked_at:
            raise ValueError("Invalid refresh token")
        try:
            expires = datetime.fromisoformat(session.expires_at)
        except ValueError as exc:
            raise ValueError("Invalid refresh token") from exc
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if expires < datetime.now(timezone.utc):
            raise ValueError("Refresh token expired")
        user = self.db.get(User, session.user_id)
        if user is None or not user.is_active:
            raise ValueError("Account disabled")
        # Rotate refresh token
        session.revoked_at = _now_iso()
        self.db.flush()
        access, refresh = self._issue_tokens(user, user_agent=session.user_agent)
        return user, access, refresh

    def logout(self, refresh_token: str | None) -> None:
        if not refresh_token:
            return
        token_hash = hash_refresh_token(refresh_token)
        session = self.db.scalar(
            select(AuthSession).where(AuthSession.refresh_token_hash == token_hash)
        )
        if session and not session.revoked_at:
            session.revoked_at = _now_iso()
            self.db.commit()

    def logout_all(self, user: User) -> int:
        sessions = self.db.scalars(
            select(AuthSession).where(
                AuthSession.user_id == user.id,
                AuthSession.revoked_at.is_(None),
            )
        ).all()
        now = _now_iso()
        for s in sessions:
            s.revoked_at = now
        self.db.commit()
        return len(sessions)

    def create_user(
        self,
        *,
        actor: User,
        email: str,
        password: str,
        full_name: str | None = None,
        role: str = UserRole.VIEWER.value,
        is_active: bool = True,
    ) -> User:
        if (actor.role or "").upper() != UserRole.ADMIN.value:
            raise PermissionError("Only ADMIN can create users")
        errors = validate_password_strength(password)
        if errors:
            raise ValueError("; ".join(errors))
        role_norm = role.upper().strip()
        if role_norm not in {r.value for r in UserRole}:
            raise ValueError("Invalid role")
        user = self._create_user(
            email=email,
            password=password,
            full_name=full_name,
            role=role_norm,
            is_active=is_active,
        )
        ensure_user_project(self.db, user)
        return user

    def set_active(self, *, actor: User, user_id: uuid.UUID, is_active: bool) -> User:
        if (actor.role or "").upper() != UserRole.ADMIN.value:
            raise PermissionError("Only ADMIN can activate/deactivate users")
        user = self.db.get(User, user_id)
        if user is None:
            raise LookupError("User not found")
        if user.id == actor.id and not is_active:
            raise ValueError("Cannot deactivate your own account")
        user.is_active = is_active
        if not is_active:
            self.logout_all(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def list_users(self) -> list[User]:
        return list(self.db.scalars(select(User).order_by(User.email)).all())

    def _create_user(
        self,
        *,
        email: str,
        password: str,
        full_name: str | None,
        role: str,
        is_active: bool,
    ) -> User:
        normalized = email.strip().lower()
        existing = self.db.scalar(select(User).where(User.email == normalized))
        if existing is not None and existing.password_hash:
            raise ValueError("Email already registered")
        if existing is not None:
            existing.password_hash = hash_password(password)
            existing.full_name = full_name or existing.full_name
            existing.role = role
            existing.is_active = is_active
            self.db.commit()
            self.db.refresh(existing)
            return existing
        user = User(
            id=uuid.uuid4(),
            email=normalized,
            full_name=full_name,
            password_hash=hash_password(password),
            role=role,
            is_active=is_active,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def _issue_tokens(self, user: User, user_agent: str | None = None) -> tuple[str, str]:
        access = create_access_token(user_id=user.id, role=user.role, email=user.email)
        refresh = generate_refresh_token()
        session = AuthSession(
            id=uuid.uuid4(),
            user_id=user.id,
            refresh_token_hash=hash_refresh_token(refresh),
            expires_at=refresh_expiry().isoformat(),
            user_agent=(user_agent or "")[:512] or None,
        )
        self.db.add(session)
        self.db.commit()
        return access, refresh


def add_project_member(db: Session, project: Project, user: User) -> ProjectMember:
    existing = db.scalar(
        select(ProjectMember).where(
            ProjectMember.project_id == project.id,
            ProjectMember.user_id == user.id,
        )
    )
    if existing:
        return existing
    row = ProjectMember(id=uuid.uuid4(), project_id=project.id, user_id=user.id)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row
