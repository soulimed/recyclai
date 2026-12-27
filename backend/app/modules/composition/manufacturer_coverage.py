"""Manufacturer evidence coverage workflow helpers — Phase 8C.

Tracks which part numbers have structured declarations vs datasheet-only vs missing.
Does not invent compositions or auto-verify extractions.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.models import ElectronicComponent, VerificationStatus
from app.modules.composition.evidence_quality import evidence_quality_report


def coverage_for_component(db: Session, component_id: UUID) -> dict[str, Any]:
    quality = evidence_quality_report(db, component_id)
    buckets = quality.get("bucket_counts") or {}
    has_verified = int(buckets.get("verified_declaration") or 0) > 0
    has_declaration = bool(quality.get("declarations"))
    has_datasheet_meta = any(d.get("has_extracted_metadata") for d in (quality.get("datasheets") or []))
    if has_verified:
        coverage = "verified_declaration"
    elif has_declaration:
        coverage = "declaration_present_unverified_or_mapped"
    elif has_datasheet_meta:
        coverage = "datasheet_extraction_only"
    else:
        coverage = "missing_manufacturer_evidence"
    return {
        "component_id": str(component_id),
        "part_number": quality.get("part_number"),
        "manufacturer": quality.get("manufacturer"),
        "coverage_tier": coverage,
        "bucket_counts": buckets,
        "declaration_count": len(quality.get("declarations") or []),
        "datasheet_count": len(quality.get("datasheets") or []),
        "review_history_count": len(quality.get("review_history") or []),
        "policy": {
            "auto_promote_extraction_to_verified": False,
            "phase5_estimation_unchanged": True,
        },
    }


def coverage_summary(db: Session, *, limit: int = 200) -> dict[str, Any]:
    rows = db.scalars(
        select(ElectronicComponent)
        .options(
            joinedload(ElectronicComponent.manufacturer),
            joinedload(ElectronicComponent.declarations),
            joinedload(ElectronicComponent.datasheets),
            joinedload(ElectronicComponent.materials),
        )
        .limit(limit)
    ).unique().all()
    tiers: dict[str, int] = {}
    items = []
    for c in rows:
        item = coverage_for_component(db, c.id)
        tiers[item["coverage_tier"]] = tiers.get(item["coverage_tier"], 0) + 1
        items.append(item)
    return {
        "schema_version": "recyclai-manufacturer-evidence-coverage-v1",
        "component_count": len(items),
        "tier_counts": tiers,
        "components": items,
        "workflow": [
            "1. Attach datasheet / extract text fields (extracted_unverified).",
            "2. Ingest structured declaration JSON/CSV/XLSX via POST /components/{id}/declarations.",
            "3. Reviewer verifies via review history — never auto-promote.",
            "4. Estimation (Phase 5) remains separate from verified declarations.",
        ],
    }
