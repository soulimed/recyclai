"""Pytest fixtures with isolated SQLite DB, upload directory, and auth."""

from __future__ import annotations

import io
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.roles import UserRole
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.modules.auth.service import AuthService
from app.modules.ingestion.bootstrap import ensure_user_project

# Import models so metadata is populated
from app.db import models  # noqa: F401
from app.db.models import User
import uuid


@pytest.fixture()
def upload_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "uploads"
    path.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("UPLOAD_DIR", str(path))
    monkeypatch.setenv("MAX_UPLOAD_SIZE_MB", "1")
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret-for-recyclai-qa")
    get_settings.cache_clear()
    return path


@pytest.fixture()
def db_session(upload_dir: Path) -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _fk(dbapi_connection, _) -> None:  # type: ignore[no-untyped-def]
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
        get_settings.cache_clear()


@pytest.fixture()
def admin_user(db_session: Session) -> User:
    user = User(
        id=uuid.uuid4(),
        email="admin@recyclai.test",
        full_name="QA Admin",
        password_hash=hash_password("AdminPassw0rd!"),
        role=UserRole.ADMIN.value,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    ensure_user_project(db_session, user)
    return user


@pytest.fixture()
def analyst_user(db_session: Session) -> User:
    user = User(
        id=uuid.uuid4(),
        email="analyst@recyclai.test",
        full_name="QA Analyst",
        password_hash=hash_password("AnalystPass1!"),
        role=UserRole.ANALYST.value,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    ensure_user_project(db_session, user)
    return user


@pytest.fixture()
def viewer_user(db_session: Session) -> User:
    user = User(
        id=uuid.uuid4(),
        email="viewer@recyclai.test",
        full_name="QA Viewer",
        password_hash=hash_password("ViewerPass1!"),
        role=UserRole.VIEWER.value,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    ensure_user_project(db_session, user)
    return user


@pytest.fixture()
def auth_header(db_session: Session, admin_user: User) -> dict[str, str]:
    access, _refresh = AuthService(db_session)._issue_tokens(admin_user)
    return {"Authorization": f"Bearer {access}"}


@pytest.fixture()
def client(db_session: Session, upload_dir: Path, auth_header: dict[str, str]) -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    class AuthedClient(TestClient):
        """Inject Authorization on API calls unless explicitly overridden."""

        def request(self, method, url, **kwargs):  # type: ignore[no-untyped-def]
            headers = dict(kwargs.pop("headers", None) or {})
            if "Authorization" not in headers and str(url).startswith("/api/"):
                # Keep auth endpoints callable without forcing header when testing login
                path = str(url)
                public_prefixes = (
                    "/api/v1/auth/login",
                    "/api/v1/auth/bootstrap",
                    "/api/v1/auth/refresh",
                    "/api/v1/auth/logout",
                    "/api/v1/health",
                    "/api/v1/ready",
                )
                if not any(path.startswith(p) for p in public_prefixes):
                    headers.update(auth_header)
            kwargs["headers"] = headers
            return super().request(method, url, **kwargs)

    with AuthedClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def sample_png_bytes() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (32, 24), color=(20, 80, 40)).save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture()
def sample_csv_bytes() -> bytes:
    return b"Manufacturer,PartNumber,Qty\nTI,LM7805,2\nST,STM32F103,1\n"


@pytest.fixture()
def sample_xlsx_bytes(tmp_path: Path) -> bytes:
    from openpyxl import Workbook

    path = tmp_path / "bom.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.append(["Manufacturer", "PartNumber", "Qty"])
    ws.append(["TI", "LM7805", 2])
    ws.append(["ST", "STM32F103", 1])
    wb.save(path)
    return path.read_bytes()


@pytest.fixture()
def sample_pdf_bytes(tmp_path: Path) -> bytes:
    import fitz

    path = tmp_path / "datasheet.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "RECYCLAI test datasheet LM7805 voltage regulator")
    doc.save(path)
    doc.close()
    return path.read_bytes()


@pytest.fixture()
def analysis_id(client: TestClient) -> str:
    response = client.post(
        "/api/v1/analyses",
        json={"title": "Phase 1A Test Analysis", "input_type": "mixed"},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]
