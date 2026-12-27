"""Security-oriented checks — Phase 7B AUTH-001 resolved with verified gaps documented."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.modules.ingestion.validation import sanitize_filename
from app.modules.reporting.storage import ReportFileStorage


def test_filename_sanitization_strips_traversal() -> None:
    cleaned = sanitize_filename("../../etc/passwd")
    assert ".." not in cleaned
    assert "/" not in cleaned.replace("\\", "/")
    assert "\\" not in cleaned


def test_upload_rejects_empty_and_exe(client: TestClient, analysis_id: str) -> None:
    empty = client.post(
        "/api/v1/uploads",
        data={"analysis_id": analysis_id},
        files={"file": ("empty.csv", BytesIO(b""), "text/csv")},
    )
    assert empty.status_code == 400

    exe = client.post(
        "/api/v1/uploads",
        data={"analysis_id": analysis_id},
        files={"file": ("malware.exe", BytesIO(b"MZ" + b"\x00" * 64), "application/octet-stream")},
    )
    assert exe.status_code in {400, 415, 422}


def test_report_path_rejects_escape(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    from app.core.config import get_settings

    get_settings.cache_clear()
    storage = ReportFileStorage()
    with pytest.raises(ValueError):
        storage.absolute_from_relative("..\\..\\windows\\system32\\config")


def test_sensitive_endpoints_require_authentication(client: TestClient) -> None:
    """AUTH-001 remediation: protected routes reject invalid/missing credentials."""
    health = client.get("/health", headers={})
    assert health.status_code == 200

    reports = client.get("/api/v1/reports", headers={"Authorization": "Bearer invalid"})
    assert reports.status_code == 401

    assistant = client.get(
        "/api/v1/assistant/capabilities",
        headers={"Authorization": "Bearer invalid"},
    )
    assert assistant.status_code == 401


def test_cors_configured_not_wildcard_by_default() -> None:
    from app.core.config import Settings

    settings = Settings()
    origins = settings.cors_origin_list
    assert "*" not in origins
    assert any("localhost" in o for o in origins)


def test_secrets_not_hardcoded_in_config_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    """Defaults in code must be empty — ignore operator .env / process env overlays."""
    from app.core.config import Settings

    for key in (
        "JWT_SECRET",
        "OPENAI_API_KEY",
        "MANUFACTURER_API_KEY",
        "LLM_PROVIDER",
    ):
        monkeypatch.delenv(key, raising=False)
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.openai_api_key == ""
    assert s.manufacturer_api_key == ""
    assert s.llm_provider == "none"
    assert s.jwt_secret == ""
