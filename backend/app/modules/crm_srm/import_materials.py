"""Idempotent import of verified CRM/SRM reference data."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    ClassificationType,
    Material,
    MaterialAlias,
    MaterialClassification,
    MaterialSource,
    RegulatoryVersion,
    RegulatoryVersionStatus,
    VerificationStatus,
)

DEFAULT_DATASET = (
    Path(__file__).resolve().parents[4] / "data" / "reference" / "materials_eu_2024_1252.json"
)


@dataclass
class ImportReport:
    materials_created: int = 0
    materials_skipped: int = 0
    materials_protected: int = 0
    aliases_created: int = 0
    classifications_created: int = 0
    classifications_skipped: int = 0
    sources_created: int = 0
    regulatory_versions_created: int = 0
    errors: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "materials_created": self.materials_created,
            "materials_skipped": self.materials_skipped,
            "materials_protected": self.materials_protected,
            "aliases_created": self.aliases_created,
            "classifications_created": self.classifications_created,
            "classifications_skipped": self.classifications_skipped,
            "sources_created": self.sources_created,
            "regulatory_versions_created": self.regulatory_versions_created,
            "errors": self.errors,
        }


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_dataset(path: Path | None = None) -> dict:
    dataset_path = path or DEFAULT_DATASET
    with dataset_path.open(encoding="utf-8") as handle:
        return json.load(handle)


def import_materials(
    db: Session,
    *,
    dataset_path: Path | None = None,
    protect_manual: bool = True,
) -> ImportReport:
    data = load_dataset(dataset_path)
    report = ImportReport()

    source_map: dict[str, MaterialSource] = {}
    for source in data.get("sources", []):
        existing = db.scalar(
            select(MaterialSource).where(MaterialSource.source_url == source["source_url"])
        )
        if existing:
            source_map[source["key"]] = existing
            continue
        row = MaterialSource(
            id=uuid.uuid4(),
            title=source["title"],
            publisher=source["publisher"],
            source_url=source["source_url"],
            document_type=source["document_type"],
            publication_date=source.get("publication_date"),
            retrieval_date=source["retrieval_date"],
            checksum=source.get("checksum"),
            verification_status=VerificationStatus(source.get("verification_status", "verified")),
        )
        db.add(row)
        source_map[source["key"]] = row
        report.sources_created += 1

    reg = data.get("regulatory_version")
    if reg:
        existing_reg = db.scalar(
            select(RegulatoryVersion).where(
                RegulatoryVersion.regulation_reference == reg["regulation_reference"],
                RegulatoryVersion.version == reg["version"],
            )
        )
        if not existing_reg:
            db.add(
                RegulatoryVersion(
                    id=uuid.uuid4(),
                    name=reg["name"],
                    regulation_reference=reg["regulation_reference"],
                    version=reg["version"],
                    effective_from=reg.get("effective_from"),
                    effective_until=reg.get("effective_until"),
                    source_url=reg["source_url"],
                    status=RegulatoryVersionStatus(reg.get("status", "active")),
                )
            )
            report.regulatory_versions_created += 1

    db.flush()

    for item in data.get("materials", []):
        try:
            _import_one_material(db, item, source_map, report, protect_manual=protect_manual, reg=reg)
        except Exception as exc:  # noqa: BLE001
            report.errors.append(f"{item.get('canonical_key')}: {exc}")

    db.commit()
    return report


def _import_one_material(
    db: Session,
    item: dict,
    source_map: dict[str, MaterialSource],
    report: ImportReport,
    *,
    protect_manual: bool,
    reg: dict | None,
) -> None:
    key = item["canonical_name"] if "canonical_name" in item else item["canonical_key"]
    existing = db.scalar(select(Material).where(Material.canonical_key == key))
    if existing and protect_manual and existing.manually_verified:
        report.materials_protected += 1
        return

    if existing is None:
        material = Material(
            id=uuid.uuid4(),
            canonical_key=key,
            standardized_name=item["standardized_name"],
            chemical_symbol=item.get("chemical_symbol"),
            chemical_formula=item.get("chemical_formula"),
            description=item.get("description"),
            atomic_number=item.get("atomic_number"),
            manually_verified=False,
        )
        db.add(material)
        db.flush()
        report.materials_created += 1
    else:
        material = existing
        report.materials_skipped += 1

    existing_aliases = {a.alias.lower() for a in material.aliases}
    for alias in item.get("aliases", []):
        alias_value = alias["alias"].strip()
        if alias_value.lower() in existing_aliases:
            continue
        db.add(
            MaterialAlias(
                id=uuid.uuid4(),
                material_id=material.id,
                alias=alias_value,
                alias_type=alias.get("alias_type", "common"),
            )
        )
        existing_aliases.add(alias_value.lower())
        report.aliases_created += 1

    # Also ensure standardized name and symbol are searchable as aliases
    for auto_alias, alias_type in (
        (material.standardized_name, "standardized"),
        (material.chemical_symbol, "symbol") if material.chemical_symbol else (None, None),
    ):
        if not auto_alias:
            continue
        if auto_alias.lower() in existing_aliases:
            continue
        db.add(
            MaterialAlias(
                id=uuid.uuid4(),
                material_id=material.id,
                alias=auto_alias,
                alias_type=alias_type or "common",
            )
        )
        existing_aliases.add(auto_alias.lower())
        report.aliases_created += 1

    reg_ref = (reg or {}).get("regulation_reference", "Regulation (EU) 2024/1252")
    reg_version = (reg or {}).get("version", "unknown")
    effective_from = (reg or {}).get("effective_from")

    for classification in item.get("classifications", []):
        ctype = ClassificationType(classification["type"])
        is_precious = ctype == ClassificationType.PRECIOUS
        row_version = "project-ref-v1" if is_precious else reg_version
        row_ref = (
            "RECYCLAI precious-materials reference"
            if is_precious
            else reg_ref
        )
        row_effective_from = "2026-12-18" if is_precious else effective_from
        exists = db.scalar(
            select(MaterialClassification).where(
                MaterialClassification.material_id == material.id,
                MaterialClassification.classification_type == ctype,
                MaterialClassification.regulatory_version == row_version,
                MaterialClassification.is_classified.is_(True),
                MaterialClassification.effective_until.is_(None),
            )
        )
        if exists:
            report.classifications_skipped += 1
            continue
        source = source_map.get(classification.get("source_key", ""))
        notes_parts = []
        if classification.get("annex"):
            notes_parts.append(f"Annex {classification['annex']} item {classification.get('item')}")
        if classification.get("notes"):
            notes_parts.append(classification["notes"])
        db.add(
            MaterialClassification(
                id=uuid.uuid4(),
                material_id=material.id,
                classification_type=ctype,
                is_classified=True,
                regulatory_reference=row_ref,
                regulatory_version=row_version,
                effective_from=row_effective_from,
                effective_until=None,
                source_id=source.id if source else None,
                verification_status=VerificationStatus.verified,
                verified_at=_now(),
                notes="; ".join(notes_parts) if notes_parts else None,
            )
        )
        report.classifications_created += 1
