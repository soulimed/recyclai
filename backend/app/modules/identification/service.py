"""Component identification orchestration."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings, get_settings
from app.db.models import (
    ClaimVerificationLevel,
    ComponentDatasheet,
    ComponentEvidence,
    ComponentReview,
    ElectronicComponent,
    EvidenceType,
    IdentificationStatus,
    Manufacturer,
    VerificationStatus,
)
from app.modules.composition.material_extraction import map_and_persist_materials
from app.modules.crm_srm.knowledge_interface import MaterialKnowledgeInterface
from app.modules.identification.normalize import normalize_manufacturer, normalize_part_number
from app.modules.identification.providers import build_providers
from app.modules.identification.providers.base_provider import ProviderCandidate
from app.modules.identification.providers.local_catalog_provider import get_synthetic_materials


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class IdentifyRequest:
    manufacturer: str | None = None
    part_number: str | None = None
    markings: str | None = None
    component_category: str | None = None
    register_if_missing: bool = True
    attach_synthetic_materials: bool = True


@dataclass
class IdentifyResult:
    status: str
    component: ElectronicComponent | None = None
    candidates: list[ElectronicComponent] = field(default_factory=list)
    provider_notes: list[dict[str, Any]] = field(default_factory=list)
    message: str | None = None


class ComponentIdentificationService:
    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.providers = build_providers(self.settings)
        self.kb = MaterialKnowledgeInterface(db)

    def resolve_manufacturer(self, name: str | None, website: str | None = None) -> Manufacturer | None:
        if not name or not name.strip():
            return None
        normalized = normalize_manufacturer(name)
        existing = self.db.scalar(
            select(Manufacturer).where(Manufacturer.normalized_name == normalized)
        )
        if existing:
            return existing
        row = Manufacturer(
            id=uuid.uuid4(),
            name=name.strip(),
            normalized_name=normalized,
            website=website,
        )
        self.db.add(row)
        self.db.flush()
        return row

    def search_component(
        self,
        *,
        q: str | None = None,
        manufacturer: str | None = None,
        part_number: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ElectronicComponent], int]:
        stmt = select(ElectronicComponent).options(
            joinedload(ElectronicComponent.manufacturer),
            joinedload(ElectronicComponent.materials),
            joinedload(ElectronicComponent.evidence),
        )
        filters = []
        needs_mfr_join = bool(manufacturer or q)
        if needs_mfr_join:
            stmt = stmt.join(Manufacturer, isouter=True)
        if part_number:
            filters.append(
                ElectronicComponent.normalized_part_number.contains(normalize_part_number(part_number))
            )
        if manufacturer:
            mfr = normalize_manufacturer(manufacturer)
            filters.append(Manufacturer.normalized_name.contains(mfr))
        if q:
            nq = normalize_part_number(q)
            mq = q.strip().lower()
            filters.append(
                or_(
                    ElectronicComponent.normalized_part_number.contains(nq),
                    ElectronicComponent.part_number.ilike(f"%{q}%"),
                    ElectronicComponent.markings.ilike(f"%{q}%"),
                    Manufacturer.normalized_name.contains(mq),
                )
            )
        if filters:
            stmt = stmt.where(*filters)
        rows = list(self.db.scalars(stmt.order_by(ElectronicComponent.created_at.desc())).unique().all())
        total = len(rows)
        return rows[offset : offset + limit], total

    def get_component(self, component_id: uuid.UUID) -> ElectronicComponent | None:
        return self.db.scalar(
            select(ElectronicComponent)
            .where(ElectronicComponent.id == component_id)
            .options(
                joinedload(ElectronicComponent.manufacturer),
                joinedload(ElectronicComponent.datasheets),
                joinedload(ElectronicComponent.declarations),
                joinedload(ElectronicComponent.materials),
                joinedload(ElectronicComponent.evidence),
                joinedload(ElectronicComponent.reviews),
            )
        )

    def register_component(
        self,
        *,
        part_number: str,
        manufacturer_name: str | None = None,
        component_name: str | None = None,
        component_family: str | None = None,
        component_category: str | None = None,
        package_type: str | None = None,
        description: str | None = None,
        technical_specifications: dict | None = None,
        markings: str | None = None,
        identification_status: IdentificationStatus = IdentificationStatus.identified,
        is_synthetic_fixture: bool = False,
        datasheet_url: str | None = None,
    ) -> ElectronicComponent:
        manufacturer = self.resolve_manufacturer(manufacturer_name)
        normalized = normalize_part_number(part_number)
        existing = self.db.scalar(
            select(ElectronicComponent).where(
                ElectronicComponent.normalized_part_number == normalized,
                ElectronicComponent.manufacturer_id == (manufacturer.id if manufacturer else None),
            )
        )
        if existing:
            return existing
        component = ElectronicComponent(
            id=uuid.uuid4(),
            manufacturer_id=manufacturer.id if manufacturer else None,
            part_number=part_number.strip(),
            normalized_part_number=normalized,
            component_name=component_name,
            component_family=component_family,
            component_category=component_category,
            package_type=package_type,
            description=description,
            technical_specifications=technical_specifications,
            markings=markings,
            identification_status=identification_status,
            is_synthetic_fixture=is_synthetic_fixture,
        )
        self.db.add(component)
        self.db.flush()
        if datasheet_url:
            self.db.add(
                ComponentDatasheet(
                    id=uuid.uuid4(),
                    component_id=component.id,
                    title=f"Datasheet {part_number}",
                    source_url=datasheet_url,
                    retrieval_date=_now(),
                    extraction_status="linked",
                    verification_status=VerificationStatus.unverified,
                )
            )
        self.db.add(
            ComponentEvidence(
                id=uuid.uuid4(),
                component_id=component.id,
                evidence_type=EvidenceType.verified_dataset
                if is_synthetic_fixture
                else EvidenceType.technical_reference,
                extracted_text=f"Registered component {part_number}",
                verification_status=VerificationStatus.verified
                if is_synthetic_fixture
                else VerificationStatus.pending_review,
                confidence=ClaimVerificationLevel.partially_verified,
                provider_name="local_registry",
            )
        )
        self.db.flush()
        return component

    def compare_candidate_matches(
        self, candidates: list[ProviderCandidate]
    ) -> list[ProviderCandidate]:
        # Prefer exact normalized part numbers; keep all for caller selection
        return sorted(candidates, key=lambda c: (c.manufacturer or "", c.part_number))

    def identify_component(self, request: IdentifyRequest) -> IdentifyResult:
        if not any([request.part_number, request.markings, request.manufacturer]):
            return IdentifyResult(status="error", message="Provide part_number, markings, or manufacturer.")

        local_rows, _ = self.search_component(
            manufacturer=request.manufacturer,
            part_number=request.part_number or request.markings,
            q=None,
            limit=20,
        )
        provider_notes: list[dict[str, Any]] = []
        external: list[ProviderCandidate] = []
        for provider in self.providers:
            response = provider.search(
                manufacturer=request.manufacturer,
                part_number=request.part_number,
                markings=request.markings,
                category=request.component_category,
            )
            provider_notes.append(
                {
                    "provider": response.provider_name,
                    "status": response.status,
                    "message": response.message,
                    "retrieval_date": response.retrieval_date,
                    "candidate_count": len(response.candidates),
                }
            )
            external.extend(response.candidates)

        external = self.compare_candidate_matches(external)

        # Prefer a unique local hit (do not re-register or re-attach materials).
        if len(local_rows) == 1:
            component = local_rows[0]
            return IdentifyResult(
                status=component.identification_status.value,
                component=component,
                candidates=local_rows,
                provider_notes=provider_notes,
            )

        if len(local_rows) > 1:
            for row in local_rows:
                row.identification_status = IdentificationStatus.needs_review
            self.db.commit()
            return IdentifyResult(
                status="needs_review",
                component=None,
                candidates=local_rows,
                provider_notes=provider_notes,
                message="Multiple local matches; manual selection required.",
            )

        if len(external) > 1:
            registered = []
            if request.register_if_missing:
                for cand in external:
                    registered.append(
                        self.register_component(
                            part_number=cand.part_number,
                            manufacturer_name=cand.manufacturer,
                            component_name=cand.component_name,
                            component_category=cand.component_category,
                            package_type=cand.package_type,
                            technical_specifications=cand.technical_specifications,
                            markings=request.markings,
                            identification_status=IdentificationStatus.candidate,
                            is_synthetic_fixture=cand.provider_name == "local_synthetic_catalog",
                            datasheet_url=cand.datasheet_url,
                        )
                    )
                self.db.commit()
            return IdentifyResult(
                status="needs_review",
                candidates=registered or local_rows,
                provider_notes=provider_notes,
                message="Multiple provider candidates; select one via review.",
            )

        if len(external) == 1 and request.register_if_missing:
            cand = external[0]
            component = self.register_component(
                part_number=cand.part_number,
                manufacturer_name=cand.manufacturer,
                component_name=cand.component_name,
                component_category=cand.component_category or request.component_category,
                package_type=cand.package_type,
                technical_specifications=cand.technical_specifications,
                markings=request.markings,
                identification_status=IdentificationStatus.identified,
                is_synthetic_fixture=cand.provider_name == "local_synthetic_catalog",
                datasheet_url=cand.datasheet_url,
            )
            if request.attach_synthetic_materials and cand.provider_name == "local_synthetic_catalog":
                materials = get_synthetic_materials(cand.part_number)
                if materials:
                    map_and_persist_materials(
                        self.db,
                        component,
                        materials,
                        declaration_type="SYNTHETIC_FIXTURE_DECLARATION",
                        evidence_type=EvidenceType.verified_dataset,
                        document_reference="synthetic://local-catalog",
                        manufacturer=cand.manufacturer,
                    )
            self.db.commit()
            component = self.get_component(component.id)
            return IdentifyResult(
                status="identified",
                component=component,
                candidates=[component] if component else [],
                provider_notes=provider_notes,
            )

        if local_rows:
            return IdentifyResult(
                status=local_rows[0].identification_status.value,
                component=local_rows[0],
                candidates=local_rows,
                provider_notes=provider_notes,
            )

        return IdentifyResult(
            status="unresolved",
            provider_notes=provider_notes,
            message="No local or provider match. No manufacturer/part invented.",
        )

    def request_manual_verification(
        self,
        component_id: uuid.UUID,
        *,
        action: str,
        reviewer_notes: str | None = None,
        selected_candidate_id: uuid.UUID | None = None,
    ) -> ComponentReview:
        component = self.get_component(component_id)
        if component is None:
            raise ValueError("Component not found")
        previous = component.identification_status.value
        if action == "confirm":
            component.identification_status = IdentificationStatus.identified
        elif action == "reject":
            component.identification_status = IdentificationStatus.rejected
        elif action == "select_candidate" and selected_candidate_id:
            selected = self.get_component(selected_candidate_id)
            if selected is None:
                raise ValueError("Selected candidate not found")
            component.identification_status = IdentificationStatus.rejected
            selected.identification_status = IdentificationStatus.identified
            component = selected
        elif action == "needs_review":
            component.identification_status = IdentificationStatus.needs_review
        else:
            raise ValueError(f"Unsupported review action: {action}")

        review = ComponentReview(
            id=uuid.uuid4(),
            component_id=component.id,
            action=action,
            reviewer_notes=reviewer_notes,
            selected_candidate_id=selected_candidate_id,
            previous_status=previous,
            new_status=component.identification_status.value,
            snapshot={
                "part_number": component.part_number,
                "manufacturer": component.manufacturer.name if component.manufacturer else None,
            },
        )
        self.db.add(review)
        self.db.commit()
        return review

    def batch_identify(self, requests: list[IdentifyRequest]) -> dict[str, Any]:
        results = []
        seen: set[str] = set()
        duplicates = 0
        failed = 0
        identified = 0
        needs_review = 0
        for req in requests:
            key = f"{normalize_manufacturer(req.manufacturer or '')}:{normalize_part_number(req.part_number or req.markings or '')}"
            if key in seen and key != ":":
                duplicates += 1
            seen.add(key)
            outcome = self.identify_component(req)
            if outcome.status == "identified":
                identified += 1
            elif outcome.status == "needs_review":
                needs_review += 1
            elif outcome.status in {"unresolved", "error"}:
                failed += 1
            results.append(
                {
                    "request": {
                        "manufacturer": req.manufacturer,
                        "part_number": req.part_number,
                        "markings": req.markings,
                    },
                    "status": outcome.status,
                    "message": outcome.message,
                    "component_id": str(outcome.component.id) if outcome.component else None,
                    "candidate_ids": [str(c.id) for c in outcome.candidates],
                    "provider_notes": outcome.provider_notes,
                }
            )
        return {
            "total": len(requests),
            "identified": identified,
            "needs_review": needs_review,
            "failed": failed,
            "duplicates": duplicates,
            "results": results,
        }

    def attach_declaration(
        self,
        component_id: uuid.UUID,
        rows: list[dict[str, Any]],
        *,
        declaration_type: str = "MANUFACTURER_DECLARATION",
        evidence_type: EvidenceType = EvidenceType.official_manufacturer_declaration,
        document_reference: str | None = None,
    ):
        component = self.get_component(component_id)
        if component is None:
            raise ValueError("Component not found")
        declaration = map_and_persist_materials(
            self.db,
            component,
            rows,
            declaration_type=declaration_type,
            evidence_type=evidence_type,
            document_reference=document_reference,
            synthetic_fixture=False,
            source_location=document_reference,
        )
        self.db.commit()
        return declaration
