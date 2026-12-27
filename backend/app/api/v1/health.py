"""Versioned health and readiness endpoints."""

from fastapi import APIRouter, HTTPException
from sqlalchemy import text

from app import __version__
from app.core.config import get_settings
from app.db.session import SessionLocal

router = APIRouter()
settings = get_settings()


@router.get("/health")
def api_health() -> dict[str, str]:
    """Liveness — process is up (no DB required)."""
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": __version__,
    }


@router.get("/ready")
def api_ready() -> dict[str, str]:
    """Readiness — database connectivity check."""
    try:
        db = SessionLocal()
        try:
            db.execute(text("SELECT 1"))
        finally:
            db.close()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc
    return {
        "status": "ready",
        "service": settings.app_name,
        "version": __version__,
        "database": "ok",
    }
