"""CRM/SRM/precious classification service — DB-backed, no hardcoded lists."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.db.models import (
    ClassificationType,
    Material,
    MaterialAlias,
    MaterialClassification,
    MaterialSource,
    RegulatoryVersion,
    VerificationStatus,
)


@dataclass
class MaterialMatch:
    material: Material
    score: float
    match_reason: str


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


class MaterialClassificationService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_material_by_id(self, material_id: uuid.UUID) -> Material | None:
        return self.db.scalar(
            select(Material)
            .where(Material.id == material_id)
            .options(
                joinedload(Material.aliases),
                joinedload(Material.classifications).joinedload(MaterialClassification.source),
            )
        )

    def get_material_by_name(self, name: str) -> list[MaterialMatch]:
        needle = _normalize(name)
        if not needle:
            return []
        materials = self.db.scalars(
            select(Material).options(joinedload(Material.aliases), joinedload(Material.classifications))
        ).unique().all()
        matches: list[MaterialMatch] = []
        for material in materials:
            candidates = [material.standardized_name, material.canonical_key] + [
                a.alias for a in material.aliases
            ]
            for candidate in candidates:
                norm = _normalize(candidate)
                if norm == needle:
                    matches.append(MaterialMatch(material, 1.0, f"exact:{candidate}"))
                    break
                # Avoid false positives from short symbols (e.g. "Co" inside "Copper")
                if min(len(needle), len(norm)) < 3:
                    continue
                if needle in norm or norm in needle:
                    matches.append(MaterialMatch(material, 0.7, f"partial:{candidate}"))
                    break
        # Deduplicate by material id keeping highest score
        best: dict[uuid.UUID, MaterialMatch] = {}
        for match in matches:
            current = best.get(match.material.id)
            if current is None or match.score > current.score:
                best[match.material.id] = match
        return sorted(best.values(), key=lambda m: (-m.score, m.material.standardized_name))

    def get_material_by_symbol(self, symbol: str) -> list[Material]:
        needle = symbol.strip()
        if not needle:
            return []
        rows = self.db.scalars(
            select(Material)
            .where(func.lower(Material.chemical_symbol) == needle.lower())
            .options(joinedload(Material.aliases), joinedload(Material.classifications))
        ).unique().all()
        return list(rows)

    def search_material_aliases(self, query: str, *, limit: int = 25) -> list[MaterialMatch]:
        return self.get_material_by_name(query)[:limit]

    def search(self, query: str, *, limit: int = 25, offset: int = 0) -> tuple[list[Material], int]:
        needle = _normalize(query)
        if not needle:
            total = self.db.scalar(select(func.count()).select_from(Material)) or 0
            rows = self.db.scalars(
                select(Material)
                .options(joinedload(Material.classifications))
                .order_by(Material.standardized_name)
                .offset(offset)
                .limit(limit)
            ).unique().all()
            return list(rows), int(total)

        matches = self.get_material_by_name(query)
        total = len(matches)
        sliced = matches[offset : offset + limit]
        return [m.material for m in sliced], total

    def get_material_classifications(
        self,
        material_id: uuid.UUID,
        *,
        include_historical: bool = True,
    ) -> list[MaterialClassification]:
        stmt = (
            select(MaterialClassification)
            .where(MaterialClassification.material_id == material_id)
            .options(joinedload(MaterialClassification.source))
            .order_by(MaterialClassification.created_at.desc())
        )
        if not include_historical:
            stmt = stmt.where(
                MaterialClassification.is_classified.is_(True),
                MaterialClassification.effective_until.is_(None),
            )
        return list(self.db.scalars(stmt).unique().all())

    def _active_classification(
        self,
        material_id: uuid.UUID,
        classification_type: ClassificationType,
    ) -> MaterialClassification | None:
        return self.db.scalar(
            select(MaterialClassification).where(
                MaterialClassification.material_id == material_id,
                MaterialClassification.classification_type == classification_type,
                MaterialClassification.is_classified.is_(True),
                MaterialClassification.effective_until.is_(None),
            )
        )

    def is_crm(self, material_id: uuid.UUID) -> bool:
        return self._active_classification(material_id, ClassificationType.CRM) is not None

    def is_srm(self, material_id: uuid.UUID) -> bool:
        return self._active_classification(material_id, ClassificationType.SRM) is not None

    def is_precious(self, material_id: uuid.UUID) -> bool:
        return self._active_classification(material_id, ClassificationType.PRECIOUS) is not None

    def get_materials_by_classification(
        self,
        classification_type: ClassificationType,
        *,
        limit: int = 50,
        offset: int = 0,
        verified_only: bool = False,
    ) -> tuple[list[Material], int]:
        filters = [
            MaterialClassification.classification_type == classification_type,
            MaterialClassification.is_classified.is_(True),
            MaterialClassification.effective_until.is_(None),
        ]
        if verified_only:
            filters.append(
                MaterialClassification.verification_status == VerificationStatus.verified
            )
        total = self.db.scalar(
            select(func.count(func.distinct(Material.id)))
            .select_from(Material)
            .join(MaterialClassification)
            .where(*filters)
        ) or 0
        rows = self.db.scalars(
            select(Material)
            .join(MaterialClassification)
            .where(*filters)
            .options(joinedload(Material.classifications))
            .order_by(Material.standardized_name)
            .offset(offset)
            .limit(limit)
        ).unique().all()
        return list(rows), int(total)

    def get_classification_history(self, material_id: uuid.UUID) -> list[MaterialClassification]:
        return self.get_material_classifications(material_id, include_historical=True)

    def get_regulatory_versions(self) -> list[RegulatoryVersion]:
        return list(
            self.db.scalars(
                select(RegulatoryVersion).order_by(RegulatoryVersion.effective_from.desc())
            ).all()
        )

    def get_sources_for_material(self, material_id: uuid.UUID) -> list[MaterialSource]:
        classifications = self.get_material_classifications(material_id)
        sources: dict[uuid.UUID, MaterialSource] = {}
        for row in classifications:
            if row.source is not None:
                sources[row.source.id] = row.source
        return list(sources.values())

    def statistics(self) -> dict:
        material_count = self.db.scalar(select(func.count()).select_from(Material)) or 0

        def count_type(ctype: ClassificationType) -> int:
            return int(
                self.db.scalar(
                    select(func.count(func.distinct(MaterialClassification.material_id))).where(
                        MaterialClassification.classification_type == ctype,
                        MaterialClassification.is_classified.is_(True),
                        MaterialClassification.effective_until.is_(None),
                    )
                )
                or 0
            )

        return {
            "materials": int(material_count),
            "crm": count_type(ClassificationType.CRM),
            "srm": count_type(ClassificationType.SRM),
            "precious": count_type(ClassificationType.PRECIOUS),
            "aliases": int(self.db.scalar(select(func.count()).select_from(MaterialAlias)) or 0),
            "sources": int(self.db.scalar(select(func.count()).select_from(MaterialSource)) or 0),
            "regulatory_versions": int(
                self.db.scalar(select(func.count()).select_from(RegulatoryVersion)) or 0
            ),
        }

    def list_materials(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        classification: ClassificationType | None = None,
        q: str | None = None,
    ) -> tuple[list[Material], int]:
        if q:
            return self.search(q, limit=limit, offset=offset)
        if classification:
            return self.get_materials_by_classification(classification, limit=limit, offset=offset)
        total = self.db.scalar(select(func.count()).select_from(Material)) or 0
        rows = self.db.scalars(
            select(Material)
            .options(joinedload(Material.classifications))
            .order_by(Material.standardized_name)
            .offset(offset)
            .limit(limit)
        ).unique().all()
        return list(rows), int(total)
