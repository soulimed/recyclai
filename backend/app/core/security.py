"""Password hashing and JWT helpers — Phase 7B."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import bcrypt
import jwt

from app.core.config import get_settings

# bcrypt truncate at 72 bytes
_MAX_PASSWORD_BYTES = 72


def hash_password(password: str) -> str:
    raw = password.encode("utf-8")[:_MAX_PASSWORD_BYTES]
    return bcrypt.hashpw(raw, bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    if not password_hash:
        return False
    raw = password.encode("utf-8")[:_MAX_PASSWORD_BYTES]
    try:
        return bcrypt.checkpw(raw, password_hash.encode("utf-8"))
    except ValueError:
        return False


def validate_password_strength(password: str) -> list[str]:
    errors: list[str] = []
    if len(password) < 10:
        errors.append("Password must be at least 10 characters.")
    if not any(c.isupper() for c in password):
        errors.append("Password must include an uppercase letter.")
    if not any(c.islower() for c in password):
        errors.append("Password must include a lowercase letter.")
    if not any(c.isdigit() for c in password):
        errors.append("Password must include a digit.")
    return errors


def resolve_jwt_secret() -> str:
    """Return JWT secret. Shared/prod environments require an explicit secret."""
    settings = get_settings()
    if settings.jwt_secret.strip():
        return settings.jwt_secret.strip()
    if settings.environment.lower() in {"development", "test", "local"}:
        # Local-only fallback — never suitable for shared deployment
        return "recyclai-dev-only-jwt-secret-not-for-shared-use"
    raise RuntimeError("JWT_SECRET must be set when ENVIRONMENT is not development/test/local")


def create_access_token(*, user_id: UUID, role: str, email: str) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "role": role,
        "email": email,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.access_token_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, resolve_jwt_secret(), algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    return jwt.decode(token, resolve_jwt_secret(), algorithms=[settings.jwt_algorithm])


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def refresh_expiry() -> datetime:
    settings = get_settings()
    return datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days)
