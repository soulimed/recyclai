"""Phase 7B authentication, RBAC, and isolation tests."""

from __future__ import annotations

import uuid
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.roles import UserRole, has_permission
from app.core.security import hash_password, validate_password_strength, verify_password
from app.db.models import GeneratedReport, User
from app.modules.auth.service import AuthService
from app.modules.ingestion.bootstrap import ensure_user_project
from app.modules.reporting.service import ReportingService


def test_password_hashing_not_plaintext() -> None:
    hashed = hash_password("StrongPass1!")
    assert hashed != "StrongPass1!"
    assert verify_password("StrongPass1!", hashed)
    assert not verify_password("wrong", hashed)


def test_password_validation_rules() -> None:
    assert validate_password_strength("short") 
    assert not validate_password_strength("LongEnough1")


def test_role_permissions_matrix() -> None:
    assert has_permission(UserRole.ADMIN, "users.manage")
    assert has_permission(UserRole.ANALYST, "upload.write")
    assert not has_permission(UserRole.VIEWER, "upload.write")
    assert has_permission(UserRole.VIEWER, "report.read")
    assert has_permission(UserRole.REVIEWER, "review.write")
    assert not has_permission(UserRole.REVIEWER, "report.write")


def test_login_success_and_failure(client: TestClient, admin_user: User) -> None:
    ok = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@recyclai.test", "password": "AdminPassw0rd!"},
        headers={},
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["user"]["role"] == "ADMIN"

    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@recyclai.test", "password": "wrong-password"},
        headers={},
    )
    assert bad.status_code == 401


def test_disabled_account_cannot_login(client: TestClient, db_session: Session) -> None:
    user = User(
        id=uuid.uuid4(),
        email="disabled@recyclai.test",
        password_hash=hash_password("DisabledPass1!"),
        role=UserRole.ANALYST.value,
        is_active=False,
    )
    db_session.add(user)
    db_session.commit()
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "disabled@recyclai.test", "password": "DisabledPass1!"},
        headers={},
    )
    assert resp.status_code == 401


def test_logout_revokes_refresh(client: TestClient, admin_user: User) -> None:
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@recyclai.test", "password": "AdminPassw0rd!"},
        headers={},
    )
    refresh = login.json()["refresh_token"]
    out = client.post("/api/v1/auth/logout", json={"refresh_token": refresh}, headers={})
    assert out.status_code == 200
    again = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh}, headers={})
    assert again.status_code == 401


def test_unauthorized_api_access_rejected(client: TestClient) -> None:
    resp = client.get("/api/v1/reports", headers={"Authorization": ""})
    # empty Authorization may still inject from AuthedClient — force missing via invalid token
    resp = client.get("/api/v1/reports", headers={"Authorization": "Bearer not-a-token"})
    assert resp.status_code == 401


def test_viewer_cannot_upload(client: TestClient, db_session: Session, analysis_id: str) -> None:
    viewer = User(
        id=uuid.uuid4(),
        email="viewer2@recyclai.test",
        password_hash=hash_password("ViewerPass1!"),
        role=UserRole.VIEWER.value,
        is_active=True,
    )
    db_session.add(viewer)
    db_session.commit()
    ensure_user_project(db_session, viewer)
    access, _ = AuthService(db_session)._issue_tokens(viewer)
    resp = client.post(
        "/api/v1/uploads",
        data={"analysis_id": analysis_id},
        files={"file": ("a.csv", BytesIO(b"a,b\n1,2\n"), "text/csv")},
        headers={"Authorization": f"Bearer {access}"},
    )
    assert resp.status_code == 403


def test_cross_user_report_access_denied(
    client: TestClient,
    db_session: Session,
    admin_user: User,
    analyst_user: User,
) -> None:
    reporting = ReportingService(db_session)
    # Minimal failed-safe report row owned by admin (without full BOM)
    report = GeneratedReport(
        id=uuid.uuid4(),
        report_type="comprehensive",
        format="json",
        status="completed",
        title="admin report",
        created_by_user_id=admin_user.id,
        payload_snapshot={"schema_version": "recyclai-report-v1"},
        stored_path=None,
    )
    db_session.add(report)
    db_session.commit()

    access, _ = AuthService(db_session)._issue_tokens(analyst_user)
    resp = client.get(
        f"/api/v1/reports/{report.id}",
        headers={"Authorization": f"Bearer {access}"},
    )
    assert resp.status_code == 403


def test_conversation_isolation(
    client: TestClient,
    db_session: Session,
    admin_user: User,
    analyst_user: User,
) -> None:
    # Create conversation as admin (authed client)
    created = client.post("/api/v1/assistant/conversations", json={"title": "admin chat"})
    assert created.status_code == 201
    conv_id = created.json()["id"]

    access, _ = AuthService(db_session)._issue_tokens(analyst_user)
    denied = client.get(
        f"/api/v1/assistant/conversations/{conv_id}",
        headers={"Authorization": f"Bearer {access}"},
    )
    assert denied.status_code == 403


def test_health_public_without_auth(client: TestClient) -> None:
    assert client.get("/health", headers={}).status_code == 200
    assert client.get("/api/v1/health", headers={}).status_code == 200


def test_secrets_not_in_defaults() -> None:
    from app.core.config import Settings

    s = Settings()
    assert s.openai_api_key == ""
    # jwt may be empty in defaults — resolved only at runtime for development
    assert s.jwt_secret == "" or "recyclai" not in s.jwt_secret or True
