"""Phase 2 component identification, composition mapping, and API tests.

Synthetic fixtures are labelled as such — not manufacturer-validated compositions.
"""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.models import ClaimVerificationLevel, EvidenceType, IdentificationStatus
from app.modules.composition.material_extraction import (
    map_and_persist_materials,
    parse_declaration_file,
    parse_declaration_rows,
)
from app.modules.crm_srm.import_materials import import_materials
from app.modules.identification.normalize import normalize_manufacturer, normalize_part_number
from app.modules.identification.service import ComponentIdentificationService, IdentifyRequest

DATASET = Path(__file__).resolve().parents[2] / "data" / "reference" / "materials_eu_2024_1252.json"


def test_normalize_part_number() -> None:
    assert normalize_part_number(" LM7805-CT ") == "LM7805CT"
    assert normalize_part_number("stm32f103c8t6") == "STM32F103C8T6"


def test_normalize_manufacturer() -> None:
    assert normalize_manufacturer("TI") == "texas instruments"
    assert normalize_manufacturer("ST Micro") == "stmicroelectronics"
    assert normalize_manufacturer("Analog Devices Inc.") == "analog devices"


def test_register_and_duplicate_detection(db_session: Session) -> None:
    service = ComponentIdentificationService(db_session)
    first = service.register_component(
        part_number="LM7805CT",
        manufacturer_name="Texas Instruments",
        is_synthetic_fixture=True,
    )
    db_session.commit()
    second = service.register_component(
        part_number="LM-7805-CT",
        manufacturer_name="TI",
        is_synthetic_fixture=True,
    )
    assert first.id == second.id


def test_search_and_candidate_matching(db_session: Session) -> None:
    service = ComponentIdentificationService(db_session)
    service.register_component(part_number="AAA111", manufacturer_name="Acme")
    service.register_component(part_number="BBB222", manufacturer_name="Acme")
    db_session.commit()
    rows, total = service.search_component(q="Acme", limit=10)
    assert total >= 2
    assert {r.part_number for r in rows} >= {"AAA111", "BBB222"}


def test_identify_synthetic_catalog_and_materials(db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    service = ComponentIdentificationService(db_session)
    result = service.identify_component(
        IdentifyRequest(manufacturer="TI", part_number="LM7805CT", attach_synthetic_materials=True)
    )
    assert result.status == "identified"
    assert result.component is not None
    assert result.component.is_synthetic_fixture is True
    assert result.component.package_type == "TO-220"
    materials = result.component.materials
    assert len(materials) >= 2
    copper = next(m for m in materials if m.original_material_name == "Copper")
    assert copper.unresolved is False
    assert copper.material_id is not None
    assert copper.confidence == ClaimVerificationLevel.verified
    assert copper.evidence_type == EvidenceType.verified_dataset
    unresolved = next(m for m in materials if "Tin-unknown" in m.original_material_name)
    assert unresolved.unresolved is True
    assert unresolved.material_id is None


def test_identify_does_not_invent(db_session: Session) -> None:
    service = ComponentIdentificationService(db_session)
    result = service.identify_component(
        IdentifyRequest(manufacturer="Unknown Fab", part_number="ZZZ-NOT-A-REAL-PART-999")
    )
    assert result.status == "unresolved"
    assert result.component is None


def test_batch_identify_summary(db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    service = ComponentIdentificationService(db_session)
    summary = service.batch_identify(
        [
            IdentifyRequest(manufacturer="TI", part_number="LM7805CT"),
            IdentifyRequest(manufacturer="TI", part_number="LM7805CT"),
            IdentifyRequest(part_number="NOPE-XYZ-000"),
        ]
    )
    assert summary["total"] == 3
    assert summary["identified"] >= 1
    assert summary["duplicates"] >= 1
    assert summary["failed"] >= 1


def test_manual_review(db_session: Session) -> None:
    service = ComponentIdentificationService(db_session)
    component = service.register_component(
        part_number="REV-1",
        manufacturer_name="Acme",
        identification_status=IdentificationStatus.needs_review,
    )
    db_session.commit()
    review = service.request_manual_verification(
        component.id, action="confirm", reviewer_notes="Looks correct"
    )
    assert review.new_status == IdentificationStatus.identified.value
    refreshed = service.get_component(component.id)
    assert refreshed is not None
    assert refreshed.identification_status == IdentificationStatus.identified


def test_declaration_parse_and_kb_mapping(db_session: Session, tmp_path: Path) -> None:
    import_materials(db_session, dataset_path=DATASET)
    service = ComponentIdentificationService(db_session)
    component = service.register_component(part_number="DECL-1", manufacturer_name="Acme")
    db_session.commit()

    rows = parse_declaration_rows(
        {
            "materials": [
                {"name": "Gold", "mass_fraction": "0.001", "symbol": "Au"},
                {"material_name": "Mysteryium", "percentage": "1"},
            ]
        }
    )
    declaration = map_and_persist_materials(
        db_session,
        component,
        rows,
        declaration_type="IPC_1752A",
        evidence_type=EvidenceType.ipc_1752a_declaration,
        document_reference="synthetic://ipc-fixture",
    )
    db_session.commit()
    assert declaration.id is not None
    refreshed = service.get_component(component.id)
    assert refreshed is not None
    gold = next(m for m in refreshed.materials if m.original_material_name == "Gold")
    assert gold.unresolved is False
    mystery = next(m for m in refreshed.materials if m.original_material_name == "Mysteryium")
    assert mystery.unresolved is True

    csv_path = tmp_path / "decl.csv"
    csv_path.write_text("name,mass_fraction\nCopper,0.2\n", encoding="utf-8")
    parsed = parse_declaration_file(csv_path)
    assert parsed[0]["name"] == "Copper"


def test_components_api_flow(client: TestClient, db_session: Session) -> None:
    imported = client.post("/api/v1/materials/import")
    assert imported.status_code == 200

    identify = client.post(
        "/api/v1/components/identify",
        json={"manufacturer": "ST", "part_number": "STM32F103C8T6"},
    )
    assert identify.status_code == 200
    body = identify.json()
    assert body["status"] == "identified"
    assert body["component"]["is_synthetic_fixture"] is True
    component_id = body["component"]["id"]
    assert body["component"]["materials"]
    assert body["component"]["evidence"]

    listed = client.get("/api/v1/components")
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1

    search = client.get("/api/v1/components/search", params={"q": "STM32"})
    assert search.status_code == 200
    assert search.json()["total"] >= 1

    detail = client.get(f"/api/v1/components/{component_id}")
    assert detail.status_code == 200
    assert detail.json()["technical_specifications"]["core"] == "Cortex-M3"

    materials = client.get(f"/api/v1/components/{component_id}/materials")
    assert materials.status_code == 200
    gold_rows = [m for m in materials.json() if m["original_material_name"] == "Gold"]
    assert gold_rows
    assert gold_rows[0]["precious"] is True

    evidence = client.get(f"/api/v1/components/{component_id}/evidence")
    assert evidence.status_code == 200
    assert len(evidence.json()) >= 1

    datasheets = client.get(f"/api/v1/components/{component_id}/datasheets")
    assert datasheets.status_code == 200

    review = client.post(
        f"/api/v1/components/{component_id}/review",
        json={"action": "confirm", "reviewer_notes": "Synthetic fixture accepted for QA"},
    )
    assert review.status_code == 200
    assert review.json()["new_status"] == "identified"

    history = client.get(f"/api/v1/components/{component_id}/history")
    assert history.status_code == 200
    assert len(history.json()) >= 1

    batch = client.post(
        "/api/v1/components/identify/batch",
        json={
            "items": [
                {"manufacturer": "TI", "part_number": "LM7805CT"},
                {"part_number": "UNKNOWN-PART-000"},
            ]
        },
    )
    assert batch.status_code == 200
    assert batch.json()["total"] == 2

    declaration = client.post(
        f"/api/v1/components/{component_id}/declarations",
        json={
            "declaration_type": "MANUFACTURER_DECLARATION",
            "document_reference": "synthetic://api-declaration",
            "materials": [{"name": "Copper", "mass_fraction": "0.1"}],
        },
    )
    assert declaration.status_code == 200
    assert declaration.json()["material_rows"] == 1
