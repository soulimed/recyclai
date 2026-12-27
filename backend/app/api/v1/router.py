"""Aggregate API v1 routes."""

from fastapi import APIRouter, Depends

from app.api.v1 import (
    analyses,
    assistant,
    auth,
    bom,
    components,
    estimation,
    health,
    materials,
    modules,
    projects,
    reports,
    uploads,
    vision,
)
from app.core.deps import get_current_user

api_router = APIRouter()

# Public: health + auth login/bootstrap/refresh/logout
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])

# Authenticated application surfaces
_auth = [Depends(get_current_user)]
api_router.include_router(modules.router, tags=["modules"], dependencies=_auth)
api_router.include_router(projects.router, prefix="/projects", tags=["projects"], dependencies=_auth)
api_router.include_router(analyses.router, prefix="/analyses", tags=["analyses"], dependencies=_auth)
api_router.include_router(uploads.router, prefix="/uploads", tags=["uploads"], dependencies=_auth)
api_router.include_router(materials.router, prefix="/materials", tags=["materials"], dependencies=_auth)
api_router.include_router(
    materials.classifications_router,
    prefix="/classifications",
    tags=["classifications"],
    dependencies=_auth,
)
api_router.include_router(
    materials.regulatory_router,
    prefix="/regulatory-versions",
    tags=["regulatory-versions"],
    dependencies=_auth,
)
api_router.include_router(components.router, prefix="/components", tags=["components"], dependencies=_auth)
api_router.include_router(bom.router, prefix="/bom", tags=["bom"], dependencies=_auth)
api_router.include_router(vision.router, prefix="/vision", tags=["vision"], dependencies=_auth)
api_router.include_router(estimation.router, prefix="/estimation", tags=["estimation"], dependencies=_auth)
api_router.include_router(reports.router, prefix="/reports", tags=["reports"], dependencies=_auth)
api_router.include_router(assistant.router, prefix="/assistant", tags=["assistant"], dependencies=_auth)
