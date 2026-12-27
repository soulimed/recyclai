"""Future-facing knowledge retrieval interface (no RAG yet)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import ClassificationType
from app.modules.crm_srm.material_classification_service import MaterialClassificationService


class MaterialKnowledgeInterface:
    """Stable facade for composition/identification modules and future RAG."""

    def __init__(self, db: Session) -> None:
        self.service = MaterialClassificationService(db)

    def lookup(self, query: str) -> list[dict[str, Any]]:
        from app.modules.crm_srm.material_classification_service import MaterialMatch

        matches = self.service.get_material_by_name(query)
        if not matches and query.strip():
            matches = [
                MaterialMatch(material, 1.0, f"symbol:{query}")
                for material in self.service.get_material_by_symbol(query)
            ]
        return [
            {
                "material_id": str(match.material.id),
                "name": match.material.standardized_name,
                "symbol": match.material.chemical_symbol,
                "score": match.score,
                "reason": match.match_reason,
                "crm": self.service.is_crm(match.material.id),
                "srm": self.service.is_srm(match.material.id),
                "precious": self.service.is_precious(match.material.id),
            }
            for match in matches
        ]

    def get_metadata(self, material_id: uuid.UUID) -> dict[str, Any] | None:
        material = self.service.get_material_by_id(material_id)
        if material is None:
            return None
        return {
            "id": str(material.id),
            "canonical_key": material.canonical_key,
            "standardized_name": material.standardized_name,
            "chemical_symbol": material.chemical_symbol,
            "chemical_formula": material.chemical_formula,
            "atomic_number": material.atomic_number,
            "description": material.description,
        }

    def get_regulatory_classification(self, material_id: uuid.UUID) -> dict[str, Any]:
        return {
            "crm": self.service.is_crm(material_id),
            "srm": self.service.is_srm(material_id),
            "precious": self.service.is_precious(material_id),
            "history": [
                {
                    "type": row.classification_type.value,
                    "regulatory_reference": row.regulatory_reference,
                    "regulatory_version": row.regulatory_version,
                    "effective_from": row.effective_from,
                    "effective_until": row.effective_until,
                    "verification_status": row.verification_status.value,
                    "notes": row.notes,
                }
                for row in self.service.get_classification_history(material_id)
            ],
        }

    def get_source_references(self, material_id: uuid.UUID) -> list[dict[str, Any]]:
        return [
            {
                "id": str(source.id),
                "title": source.title,
                "publisher": source.publisher,
                "source_url": source.source_url,
                "document_type": source.document_type,
                "verification_status": source.verification_status.value,
            }
            for source in self.service.get_sources_for_material(material_id)
        ]

    def materials_by_type(self, classification: str) -> list[dict[str, Any]]:
        ctype = ClassificationType(classification.upper())
        materials, _ = self.service.get_materials_by_classification(ctype, limit=500)
        return [
            {
                "id": str(m.id),
                "name": m.standardized_name,
                "symbol": m.chemical_symbol,
            }
            for m in materials
        ]
