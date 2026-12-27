"""Material declaration extraction and KB mapping."""

from __future__ import annotations

import csv
import io
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from sqlalchemy.orm import Session

from app.db.models import (
    ClaimVerificationLevel,
    ComponentMaterial,
    ElectronicComponent,
    EstimationStatus,
    EvidenceType,
    MaterialDeclaration,
    VerificationStatus,
)
from app.modules.crm_srm.knowledge_interface import MaterialKnowledgeInterface


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_declaration_rows(payload: list[dict[str, Any]] | dict[str, Any]) -> list[dict[str, Any]]:
    if isinstance(payload, dict):
        if "materials" in payload:
            return list(payload["materials"])
        return [payload]
    return list(payload)


def parse_declaration_file(path: Path) -> list[dict[str, Any]]:
    suffix = path.suffix.lower()
    if suffix == ".json":
        return parse_declaration_rows(json.loads(path.read_text(encoding="utf-8")))
    if suffix == ".csv":
        text = path.read_text(encoding="utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        return [dict(row) for row in reader]
    if suffix == ".xlsx":
        wb = load_workbook(path, read_only=True, data_only=True)
        try:
            sheet = wb.active
            rows = list(sheet.iter_rows(values_only=True))
            if not rows:
                return []
            headers = [str(h).strip() if h is not None else "" for h in rows[0]]
            out = []
            for row in rows[1:]:
                item = {
                    headers[i]: ("" if row[i] is None else str(row[i]))
                    for i in range(min(len(headers), len(row)))
                }
                if any(v.strip() for v in item.values()):
                    out.append(item)
            return out
        finally:
            wb.close()
    raise ValueError(f"Unsupported declaration format: {suffix}")


def _row_name(row: dict[str, Any]) -> str:
    for key in ("name", "material", "material_name", "substance", "Material"):
        if key in row and str(row[key]).strip():
            return str(row[key]).strip()
    raise ValueError(f"Material name missing in row: {row}")


def _row_fraction(row: dict[str, Any]) -> str | None:
    for key in ("mass_fraction", "fraction", "percentage", "wt_percent", "MassFraction"):
        if key in row and str(row[key]).strip():
            return str(row[key]).strip()
    return None


def map_and_persist_materials(
    db: Session,
    component: ElectronicComponent,
    rows: list[dict[str, Any]],
    *,
    declaration_type: str,
    evidence_type: EvidenceType,
    document_reference: str | None = None,
    manufacturer: str | None = None,
    synthetic_fixture: bool = False,
    source_location: str | None = None,
) -> MaterialDeclaration:
    kb = MaterialKnowledgeInterface(db)
    declaration = MaterialDeclaration(
        id=uuid.uuid4(),
        component_id=component.id,
        declaration_type=declaration_type,
        manufacturer=manufacturer or (component.manufacturer.name if component.manufacturer else None),
        document_reference=document_reference,
        verification_status=VerificationStatus.unverified,
        extraction_date=_now(),
        raw_payload={
            "materials": rows,
            "synthetic_fixture": synthetic_fixture,
            "source_location": source_location,
        },
    )
    db.add(declaration)
    db.flush()

    for row in rows:
        original = _row_name(row)
        symbol = None
        for key in ("symbol", "chemical_symbol", "Symbol"):
            if key in row and str(row[key]).strip():
                symbol = str(row[key]).strip()
                break
        matches = kb.lookup(original)
        if not matches and symbol:
            matches = kb.lookup(symbol)

        material_id = None
        unresolved = True
        mapping_notes = None
        confidence = ClaimVerificationLevel.unresolved
        verification = VerificationStatus.unverified
        estimation = EstimationStatus.not_estimated

        exact = [m for m in matches if m["score"] >= 1.0]
        chosen = exact[0] if len(exact) == 1 else (matches[0] if len(matches) == 1 and matches[0]["score"] >= 0.7 else None)

        if chosen is not None:
            material_id = uuid.UUID(chosen["material_id"])
            unresolved = False
            mapping_notes = f"Mapped via MaterialKnowledgeInterface ({chosen['reason']})"
            if evidence_type in {
                EvidenceType.official_manufacturer_declaration,
                EvidenceType.ipc_1752a_declaration,
                EvidenceType.verified_dataset,
            }:
                confidence = ClaimVerificationLevel.verified
                verification = VerificationStatus.verified
            elif evidence_type == EvidenceType.manufacturer_datasheet:
                confidence = ClaimVerificationLevel.partially_verified
                verification = VerificationStatus.pending_review
            else:
                confidence = ClaimVerificationLevel.estimated
                estimation = EstimationStatus.estimated
        elif len(matches) > 1:
            mapping_notes = (
                "Ambiguous material matches: "
                + ", ".join(m["name"] for m in matches[:5])
                + ". Left unresolved for review."
            )
        else:
            mapping_notes = "No MaterialKnowledgeInterface match; original name preserved."

        db.add(
            ComponentMaterial(
                id=uuid.uuid4(),
                component_id=component.id,
                material_id=material_id,
                declaration_id=declaration.id,
                original_material_name=original,
                mass_fraction=_row_fraction(row),
                mass_value=str(row["mass_value"]) if row.get("mass_value") is not None else None,
                unit=str(row.get("unit") or row.get("Unit") or "") or None,
                evidence_type=evidence_type,
                confidence=confidence,
                estimation_status=estimation,
                verification_status=verification,
                unresolved=unresolved,
                mapping_notes=mapping_notes,
            )
        )
    db.flush()
    return declaration
