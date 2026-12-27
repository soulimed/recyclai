"""Module registry status — Phase 0 stubs only."""

from fastapi import APIRouter

from app.modules import (
    agent,
    composition,
    crm_srm,
    documents,
    identification,
    ingestion,
    mass_estimation,
    recycling,
    reporting,
    vision,
)

router = APIRouter()

_MODULE_PACKAGES = [
    ingestion,
    vision,
    identification,
    documents,
    crm_srm,
    composition,
    mass_estimation,
    agent,
    reporting,
    recycling,
]


@router.get("/modules")
def list_modules() -> dict[str, list[dict[str, str]]]:
    return {"modules": [pkg.module_status() for pkg in _MODULE_PACKAGES]}
