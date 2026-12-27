"""Material evidence quality helpers — distinguish declarations vs estimates."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.models import (
    ClaimVerificationLevel,
    ComponentMaterial,
    ComponentReview,
    ElectronicComponent,
    EvidenceType,
    VerificationStatus,
)


DECLARATION_EVIDENCE = {
    EvidenceType.official_manufacturer_declaration,
    EvidenceType.ipc_1752a_declaration,
    EvidenceType.verified_dataset,
}


def classify_material_row(mat: ComponentMaterial) -> dict[str, Any]:
    """Human-readable quality bucket for a component material row."""
    if mat.verification_status == VerificationStatus.verified and mat.confidence == ClaimVerificationLevel.verified:
        bucket = "verified_declaration"
    elif mat.evidence_type in DECLARATION_EVIDENCE:
        bucket = "manufacturer_backed_pending_or_mapped"
    elif mat.estimation_status.value == "estimated" or mat.confidence == ClaimVerificationLevel.estimated:
        bucket = "estimate"
    elif mat.unresolved:
        bucket = "unresolved_missing"
    else:
        bucket = "extracted_unverified"
    return {
        "component_material_id": str(mat.id),
        "original_material_name": mat.original_material_name,
        "bucket": bucket,
        "verification_status": mat.verification_status.value,
        "confidence": mat.confidence.value,
        "evidence_type": mat.evidence_type.value,
        "estimation_status": mat.estimation_status.value,
        "mass_value": mat.mass_value,
        "mass_fraction": mat.mass_fraction,
        "unit": mat.unit,
        "unresolved": mat.unresolved,
        "mapping_notes": mat.mapping_notes,
        "never_auto_verified_from_estimate": True,
    }


def evidence_quality_report(db: Session, component_id: UUID) -> dict[str, Any]:
    component = db.scalars(
        select(ElectronicComponent)
        .where(ElectronicComponent.id == component_id)
        .options(
            joinedload(ElectronicComponent.materials),
            joinedload(ElectronicComponent.declarations),
            joinedload(ElectronicComponent.evidence),
            joinedload(ElectronicComponent.reviews),
            joinedload(ElectronicComponent.datasheets),
            joinedload(ElectronicComponent.manufacturer),
        )
    ).unique().first()
    if component is None:
        raise ValueError("Component not found")

    material_rows = [classify_material_row(m) for m in component.materials or []]
    buckets: dict[str, int] = {}
    for row in material_rows:
        buckets[row["bucket"]] = buckets.get(row["bucket"], 0) + 1

    declarations = [
        {
            "id": str(d.id),
            "declaration_type": d.declaration_type,
            "manufacturer": d.manufacturer,
            "document_reference": d.document_reference,
            "verification_status": d.verification_status.value,
            "extraction_date": d.extraction_date,
        }
        for d in component.declarations or []
    ]
    evidence = [
        {
            "id": str(e.id),
            "evidence_type": e.evidence_type.value,
            "verification_status": e.verification_status.value,
            "confidence": e.confidence.value,
            "document_page": e.document_page,
            "provider_name": e.provider_name,
            "source_url": e.source_url,
        }
        for e in component.evidence or []
    ]
    reviews = [
        {
            "id": str(r.id),
            "action": r.action,
            "reviewer_notes": r.reviewer_notes,
            "previous_status": r.previous_status,
            "new_status": r.new_status,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in component.reviews or []
    ]
    datasheets = [
        {
            "id": str(ds.id),
            "title": ds.title,
            "source_url": ds.source_url,
            "extraction_status": ds.extraction_status,
            "verification_status": ds.verification_status.value,
            "has_extracted_metadata": bool(ds.extracted_metadata),
        }
        for ds in component.datasheets or []
    ]

    return {
        "schema_version": "recyclai-material-evidence-quality-v1",
        "component_id": str(component.id),
        "part_number": component.part_number,
        "manufacturer": component.manufacturer.name if component.manufacturer else None,
        "bucket_counts": buckets,
        "materials": material_rows,
        "declarations": declarations,
        "evidence": evidence,
        "review_history": reviews,
        "datasheets": datasheets,
        "policy": {
            "crm_srm_from_regulatory_kb_only": True,
            "estimates_not_auto_promoted_to_verified": True,
            "mass_requires_explicit_documentation_or_estimation_module": True,
        },
    }


def record_evidence_review(
    db: Session,
    component_id: UUID,
    *,
    action: str,
    reviewer_notes: str | None = None,
    previous_status: str | None = None,
    new_status: str | None = None,
    snapshot: dict[str, Any] | None = None,
) -> ComponentReview:
    """Append a ComponentReview row — does not silently flip verification flags."""
    import uuid

    review = ComponentReview(
        id=uuid.uuid4(),
        component_id=component_id,
        action=action,
        reviewer_notes=reviewer_notes,
        previous_status=previous_status,
        new_status=new_status,
        snapshot=snapshot,
    )
    db.add(review)
    db.flush()
    return review
