"""Phase 7D multi-user isolation and light concurrency (SQLite — not production scale)."""

from __future__ import annotations

import time
import uuid
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.roles import UserRole
from app.core.security import hash_password
from app.db.models import GeneratedReport, User
from app.modules.auth.service import AuthService
from app.modules.ingestion.bootstrap import ensure_user_project


def _user(db: Session, email: str, role: str) -> User:
    u = User(
        id=uuid.uuid4(),
        email=email,
        password_hash=hash_password("MultiUserPass1!"),
        role=role,
        is_active=True,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    ensure_user_project(db, u)
    return u


def _token(db: Session, user: User) -> str:
    access, _ = AuthService(db)._issue_tokens(user)
    return access


def test_cross_project_analysis_isolation(client: TestClient, db_session: Session) -> None:
    a = _user(db_session, "mu-a@recyclai.test", UserRole.ANALYST.value)
    b = _user(db_session, "mu-b@recyclai.test", UserRole.ANALYST.value)
    ta, tb = _token(db_session, a), _token(db_session, b)

    created = client.post(
        "/api/v1/analyses",
        json={"title": "A private", "input_type": "mixed"},
        headers={"Authorization": f"Bearer {ta}"},
    )
    assert created.status_code == 201
    aid = created.json()["id"]

    denied = client.get(
        f"/api/v1/analyses/{aid}",
        headers={"Authorization": f"Bearer {tb}"},
    )
    assert denied.status_code == 403

    allowed = client.get(
        f"/api/v1/analyses/{aid}",
        headers={"Authorization": f"Bearer {ta}"},
    )
    assert allowed.status_code == 200


def test_viewer_blocked_from_writes(client: TestClient, db_session: Session, analysis_id: str) -> None:
    viewer = _user(db_session, "mu-view@recyclai.test", UserRole.VIEWER.value)
    tv = _token(db_session, viewer)
    resp = client.post(
        "/api/v1/analyses",
        json={"title": "should fail", "input_type": "mixed"},
        headers={"Authorization": f"Bearer {tv}"},
    )
    assert resp.status_code == 403


def test_sequential_multi_user_uploads_and_reports(client: TestClient, db_session: Session) -> None:
    """Realistic sequential multi-user smoke with timings (not a scalability claim)."""
    users = [
        _user(db_session, f"mu-load{i}@recyclai.test", UserRole.ANALYST.value) for i in range(3)
    ]
    tokens = [_token(db_session, u) for u in users]
    t0 = time.perf_counter()
    analysis_ids = []
    for tok in tokens:
        r = client.post(
            "/api/v1/analyses",
            json={"title": "load", "input_type": "bom"},
            headers={"Authorization": f"Bearer {tok}"},
        )
        assert r.status_code == 201
        analysis_ids.append(r.json()["id"])
        up = client.post(
            "/api/v1/uploads",
            data={"analysis_id": analysis_ids[-1]},
            files={"file": ("b.csv", BytesIO(b"Manufacturer,PartNumber,Qty\nTI,LM7805,1\n"), "text/csv")},
            headers={"Authorization": f"Bearer {tok}"},
        )
        assert up.status_code == 201
    elapsed = time.perf_counter() - t0

    # Cross-user report isolation
    report = GeneratedReport(
        id=uuid.uuid4(),
        report_type="comprehensive",
        format="json",
        status="completed",
        title="owned by user0",
        created_by_user_id=users[0].id,
        payload_snapshot={"schema_version": "recyclai-report-v1"},
    )
    db_session.add(report)
    db_session.commit()
    leak = client.get(
        f"/api/v1/reports/{report.id}",
        headers={"Authorization": f"Bearer {tokens[1]}"},
    )
    assert leak.status_code == 403

    out = Path(__file__).resolve().parents[3] / "qa-reports" / "phase7d"
    out.mkdir(parents=True, exist_ok=True)
    (out / "multi-user-raw.json").write_text(
        __import__("json").dumps(
            {
                "users": 3,
                "analyses_created": len(analysis_ids),
                "elapsed_seconds": round(elapsed, 4),
                "cross_user_report_denied": True,
                "note": "Sequential SQLite smoke — not production concurrency certification.",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    assert elapsed < 30.0


def test_disabled_user_cannot_use_api(client: TestClient, db_session: Session) -> None:
    user = _user(db_session, "mu-dis@recyclai.test", UserRole.ANALYST.value)
    user.is_active = False
    db_session.commit()
    access, _ = AuthService(db_session)._issue_tokens(user)
    # Token may still decode but deps reject inactive
    resp = client.get("/api/v1/projects", headers={"Authorization": f"Bearer {access}"})
    assert resp.status_code == 403
