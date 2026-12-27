"""Phase 1B material knowledge base tests."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import ClassificationType, Material
from app.modules.crm_srm.import_materials import import_materials
from app.modules.crm_srm.material_classification_service import MaterialClassificationService

DATASET = Path(__file__).resolve().parents[2] / "data" / "reference" / "materials_eu_2024_1252.json"


def test_import_idempotent(db_session: Session) -> None:
    first = import_materials(db_session, dataset_path=DATASET)
    assert first.materials_created > 30
    assert first.errors == []
    second = import_materials(db_session, dataset_path=DATASET)
    assert second.materials_created == 0
    assert second.classifications_created == 0
    assert second.errors == []


def test_crm_srm_precious_and_lookups(db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    service = MaterialClassificationService(db_session)

    cobalt_matches = service.get_material_by_name("Cobalt")
    assert len(cobalt_matches) >= 1
    cobalt = cobalt_matches[0].material
    assert service.is_crm(cobalt.id)
    assert service.is_srm(cobalt.id)

    gold_matches = service.get_material_by_symbol("Au")
    assert len(gold_matches) == 1
    gold = gold_matches[0]
    assert service.is_precious(gold.id)
    assert not service.is_crm(gold.id)
    assert not service.is_srm(gold.id)

    alias_hits = service.search_material_aliases("Wolfram")
    assert any(hit.material.canonical_key == "tungsten" for hit in alias_hits)

    _crm_materials, crm_total = service.get_materials_by_classification(ClassificationType.CRM)
    assert crm_total >= 34

    history = service.get_classification_history(cobalt.id)
    assert len(history) >= 2
    sources = service.get_sources_for_material(cobalt.id)
    assert len(sources) >= 1
    versions = service.get_regulatory_versions()
    assert len(versions) >= 1


def test_multiple_classifications_copper(db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    service = MaterialClassificationService(db_session)
    copper = service.get_material_by_name("Copper")[0].material
    types = {c.classification_type for c in service.get_material_classifications(copper.id)}
    assert ClassificationType.CRM in types
    assert ClassificationType.SRM in types


def test_protect_manually_verified(db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    material = db_session.scalar(select(Material).where(Material.canonical_key == "cobalt"))
    assert material is not None
    material.manually_verified = True
    material.standardized_name = "Cobalt (manual)"
    db_session.commit()
    report = import_materials(db_session, dataset_path=DATASET)
    assert report.materials_protected >= 1
    refreshed = db_session.scalar(select(Material).where(Material.canonical_key == "cobalt"))
    assert refreshed is not None
    assert refreshed.standardized_name == "Cobalt (manual)"


def test_materials_api(client: TestClient, db_session: Session) -> None:
    imported = client.post("/api/v1/materials/import")
    assert imported.status_code == 200
    body = imported.json()
    assert body["materials_created"] > 0

    stats = client.get("/api/v1/materials/statistics")
    assert stats.status_code == 200
    assert stats.json()["crm"] >= 34

    listed = client.get("/api/v1/materials", params={"limit": 10, "offset": 0})
    assert listed.status_code == 200
    assert listed.json()["total"] > 10
    assert len(listed.json()["items"]) == 10

    search = client.get("/api/v1/materials/search", params={"q": "Li"})
    assert search.status_code == 200
    assert search.json()["matches"]

    crm = client.get("/api/v1/classifications/crm", params={"limit": 5})
    assert crm.status_code == 200
    assert crm.json()["total"] >= 34

    precious = client.get("/api/v1/classifications/precious")
    assert precious.status_code == 200
    assert precious.json()["total"] >= 2

    material_id = listed.json()["items"][0]["id"]
    detail = client.get(f"/api/v1/materials/{material_id}")
    assert detail.status_code == 200
    assert "classifications" in detail.json()

    sources = client.get(f"/api/v1/materials/{material_id}/sources")
    assert sources.status_code == 200

    versions = client.get("/api/v1/regulatory-versions")
    assert versions.status_code == 200
    assert len(versions.json()) >= 1

    missing = client.get("/api/v1/materials/00000000-0000-4000-8000-000000000099")
    assert missing.status_code == 404

    again = client.post("/api/v1/materials/import")
    assert again.status_code == 200
    assert again.json()["materials_created"] == 0


def test_ambiguous_search_returns_multiple(db_session: Session) -> None:
    import_materials(db_session, dataset_path=DATASET)
    service = MaterialClassificationService(db_session)
    matches = service.get_material_by_name("rare earth")
    assert len(matches) >= 2
