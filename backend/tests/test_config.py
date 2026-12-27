"""Settings tests."""

from app.core.config import Settings


def test_cors_origin_list_parsing() -> None:
    settings = Settings(cors_origins="http://localhost:5173, http://localhost:3000")
    assert settings.cors_origin_list == [
        "http://localhost:5173",
        "http://localhost:3000",
    ]


def test_default_app_name() -> None:
    settings = Settings()
    assert settings.app_name == "RECYCLAI"
