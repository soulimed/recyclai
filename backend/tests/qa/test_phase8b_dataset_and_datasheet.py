"""Phase 8B — dataset integrity, datasheet extraction, evidence quality (no fabricated PCB labels)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.models import EvidenceType
from app.modules.composition.evidence_quality import classify_material_row, evidence_quality_report
from app.modules.composition.material_extraction import map_and_persist_materials
from app.modules.documents.datasheet_extraction import extract_datasheet_fields
from app.modules.identification.service import ComponentIdentificationService
from app.modules.vision.dataset import (
    annotation_integrity,
    dataset_statistics,
    ensure_dataset_layout,
    validate_board_splits,
)


VISION_ROOT = Path(__file__).resolve().parents[3] / "data" / "vision"


def test_dataset_layout_empty_but_valid() -> None:
    """Layout remains valid whether empty (dev) or after a real Phase 8C import."""
    ensure_dataset_layout(VISION_ROOT)
    stats = dataset_statistics(VISION_ROOT)
    assert stats["annotation_integrity"]["fabricated_annotations"] is False
    integrity = annotation_integrity(VISION_ROOT)
    assert integrity["valid"] is True
    if stats["labelled_sample_count"] == 0:
        assert stats["data_class"] == "empty_or_unlabelled"
        assert stats["accuracy_claim_allowed"] is False
        assert stats["real_world_evaluation_ready"] is False
        board = validate_board_splits(VISION_ROOT)
        assert board["checked"] is False
        assert integrity["box_count"] == 0
    else:
        assert stats["data_class"] == "real_labelled"
        assert integrity["box_count"] > 0
        # Real imports still must not invent accuracy without eval artifacts
        assert isinstance(stats["accuracy_claim_allowed"], bool)


def test_annotation_integrity_rejects_bad_yolo(tmp_path: Path) -> None:
    ensure_dataset_layout(tmp_path)
    img = tmp_path / "train" / "images" / "a.png"
    # minimal PNG
    img.write_bytes(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
        b"\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    (tmp_path / "train" / "labels" / "a.txt").write_text("99 0.5 0.5 0.2 0.2\n", encoding="utf-8")
    report = annotation_integrity(tmp_path)
    assert report["valid"] is False
    assert any("out of range" in i for i in report["issues"])


def test_datasheet_extraction_explicit_mass_and_no_dim_mass() -> None:
    text = """
    Manufacturer: Texas Instruments
    Part Number: LM7805CT
    Package: TO-220
    Package dimensions: 10.0 x 4.5 x 15.0 mm
    Unit weight (typical): 2.0 g
    RoHS compliant
    Material declaration: Copper leadframe, epoxy mold compound
    """
    report = extract_datasheet_fields(text, filename="LM7805CT.pdf")
    fields = report["fields"]
    assert fields["manufacturer"]["evidence_class"] == "extracted_unverified"
    assert "Texas" in (fields["manufacturer"]["value"] or "")
    assert fields["part_number"]["value"]
    assert fields["package"]["value"]
    assert fields["dimensions"]["value"]
    assert "Do NOT convert" in (fields["dimensions"]["notes"] or "")
    assert fields["component_mass"]["evidence_class"] == "extracted_unverified"
    assert "2.0 g" in (fields["component_mass"]["value"] or "")
    assert report["policy"]["mass_from_dimensions"] == "forbidden"

    no_mass = extract_datasheet_fields(
        "Manufacturer: Acme\nPackage dimensions: 5 x 5 x 1 mm\n",
        filename="x.pdf",
    )
    assert no_mass["fields"]["component_mass"]["evidence_class"] == "missing"
    assert "not be inferred" in (no_mass["fields"]["component_mass"]["notes"] or "")


def test_evidence_quality_buckets(db_session: Session) -> None:
    svc = ComponentIdentificationService(db_session)
    component = svc.register_component(part_number="8B-TEST-PN", manufacturer_name="Acme", is_synthetic_fixture=True)
    map_and_persist_materials(
        db_session,
        component,
        [{"name": "Gold", "mass_fraction": "0.1", "symbol": "Au"}],
        declaration_type="MANUFACTURER_DECLARATION",
        evidence_type=EvidenceType.official_manufacturer_declaration,
        document_reference="test://8b",
        synthetic_fixture=True,
        source_location="test://8b",
    )
    db_session.commit()
    report = evidence_quality_report(db_session, component.id)
    assert report["part_number"] == "8B-TEST-PN"
    assert report["bucket_counts"]
    assert report["policy"]["estimates_not_auto_promoted_to_verified"] is True
    row = classify_material_row(component.materials[0])
    assert row["never_auto_verified_from_estimate"] is True


def test_api_datasheet_extract_and_evidence_quality(client: TestClient, db_session: Session) -> None:
    svc = ComponentIdentificationService(db_session)
    component = svc.register_component(part_number="8B-API-PN", manufacturer_name="Acme", is_synthetic_fixture=True)
    db_session.commit()
    cid = str(component.id)
    res = client.post(
        f"/api/v1/components/{cid}/datasheets/extract-text",
        json={
            "text": "Manufacturer: Acme\nPart Number: 8B-API-PN\nUnit weight: 1.5 g\n",
            "filename": "8B-API-PN.pdf",
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["fields"]["component_mass"]["value"]
    quality = client.get(f"/api/v1/components/{cid}/evidence-quality")
    assert quality.status_code == 200
    assert quality.json()["component_id"] == cid


def test_assistant_new_tools(client: TestClient, db_session: Session) -> None:
    from app.modules.agent.tools import AssistantTools

    tools = AssistantTools(db_session)
    explained = tools.explain_datasheet_extraction(
        text="Manufacturer: Foo\nPart Number: BAR123\nRoHS compliant\n",
        filename="BAR123.pdf",
    )
    assert explained["ok"] is True
    assert explained["evidence"]
    unc = tools.explain_pcb_detection_uncertainty()
    assert unc["ok"] is True
    assert unc["data"]["policy"]["pcb_image_is_not_material_composition_evidence"] is True
