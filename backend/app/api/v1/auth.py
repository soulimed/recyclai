"""Authentication and user-management API — Phase 7B."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import CurrentUser, require_roles
from app.core.roles import UserRole
from app.db.models import User
from app.db.session import get_db
from app.modules.auth.service import AuthService
from app.schemas.auth import (
    BootstrapRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    TokenResponse,
    UserActiveUpdate,
    UserCreateRequest,
    UserRead,
)

router = APIRouter()


def _token_response(user: User, access: str, refresh: str) -> TokenResponse:
    settings = get_settings()
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in_minutes=settings.access_token_expire_minutes,
        user=UserRead.model_validate(user),
    )


@router.post("/bootstrap", response_model=TokenResponse)
def bootstrap(body: BootstrapRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Create the first ADMIN when no login-capable users exist."""
    service = AuthService(db)
    try:
        user, access, refresh = service.bootstrap_admin(
            email=body.email,
            password=body.password,
            full_name=body.full_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _token_response(user, access, refresh)


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    service = AuthService(db)
    try:
        user, access, refresh = service.login(
            email=body.email,
            password=body.password,
            user_agent=request.headers.get("user-agent"),
        )
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    return _token_response(user, access, refresh)


@router.post("/refresh", response_model=TokenResponse)
def refresh(body: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    service = AuthService(db)
    try:
        user, access, refresh_token = service.refresh(body.refresh_token)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    return _token_response(user, access, refresh_token)


@router.post("/logout")
def logout(body: LogoutRequest, db: Session = Depends(get_db)) -> dict:
    AuthService(db).logout(body.refresh_token)
    return {"status": "ok"}


@router.get("/me", response_model=UserRead)
def me(user: CurrentUser) -> UserRead:
    return UserRead.model_validate(user)


@router.get("/users", response_model=list[UserRead])
def list_users(
    user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[UserRead]:
    return [UserRead.model_validate(u) for u in AuthService(db).list_users()]


@router.post("/users", response_model=UserRead, status_code=201)
def create_user(
    body: UserCreateRequest,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> UserRead:
    service = AuthService(db)
    try:
        created = service.create_user(
            actor=actor,
            email=body.email,
            password=body.password,
            full_name=body.full_name,
            role=body.role,
            is_active=body.is_active,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return UserRead.model_validate(created)


@router.patch("/users/{user_id}/active", response_model=UserRead)
def set_user_active(
    user_id: UUID,
    body: UserActiveUpdate,
    actor: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> UserRead:
    service = AuthService(db)
    try:
        updated = service.set_active(actor=actor, user_id=user_id, is_active=body.is_active)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return UserRead.model_validate(updated)
