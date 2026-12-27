"""Role-based access control definitions — Phase 7B."""

from __future__ import annotations

from enum import Enum


class UserRole(str, Enum):
    ADMIN = "ADMIN"
    ANALYST = "ANALYST"
    REVIEWER = "REVIEWER"
    VIEWER = "VIEWER"


# Permission capabilities checked by backend dependencies
PERMISSIONS: dict[UserRole, frozenset[str]] = {
    UserRole.ADMIN: frozenset(
        {
            "users.manage",
            "system.configure",
            "project.write",
            "project.read",
            "upload.write",
            "analysis.write",
            "analysis.read",
            "review.write",
            "report.write",
            "report.read",
            "assistant.write",
            "assistant.read",
            "materials.import",
            "materials.read",
        }
    ),
    UserRole.ANALYST: frozenset(
        {
            "project.write",
            "project.read",
            "upload.write",
            "analysis.write",
            "analysis.read",
            "review.write",
            "report.write",
            "report.read",
            "assistant.write",
            "assistant.read",
            "materials.read",
        }
    ),
    UserRole.REVIEWER: frozenset(
        {
            "project.read",
            "analysis.read",
            "review.write",
            "report.read",
            "assistant.read",
            "materials.read",
        }
    ),
    UserRole.VIEWER: frozenset(
        {
            "project.read",
            "analysis.read",
            "report.read",
            "assistant.read",
            "materials.read",
        }
    ),
}


def has_permission(role: str | UserRole, permission: str) -> bool:
    try:
        role_enum = UserRole(role) if not isinstance(role, UserRole) else role
    except ValueError:
        return False
    return permission in PERMISSIONS.get(role_enum, frozenset())
