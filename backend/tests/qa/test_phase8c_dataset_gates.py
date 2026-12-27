"""Phase 8C — quality gates, local import dry-run, auth on datasheet extract."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.db.models import User
from app.modules.identification.service import ComponentIdentificationService
from app.modules.vision.dataset.class_remap import build_id_map, remap_label_text
from app.modules.vision.dataset.local_import import import_local_yolo_tree
from app.modules.vision.dataset.quality_gates import evaluate_quality_gates
from app.modules.vision.dataset.class_remap import NAME_ALIASES
from app.modules.vision.dataset.roboflow_import import board_id_from_stem, import_roboflow_yolo_export
from app.modules.vision.dataset.yolo_export_import import board_id_from_kaggle_stem, import_yolo_export


def test_quality_gates_blocked_on_empty_dataset(tmp_path: Path) -> None:
    for split in ("train", "val", "test"):
        (tmp_path / split / "images").mkdir(parents=True)
        (tmp_path / split / "labels").mkdir(parents=True)
    report = evaluate_quality_gates(tmp_path)
    assert report["overall_status"] == "blocked"
    assert "paired_samples" in report["failed"]
    assert report["statistics"]["paired_samples"] == 0
    assert "fabricate" in (report.get("note") or "").lower() or "BLOCKED" in (report.get("note") or "")


def test_local_import_dry_run_skips_unlabelled(tmp_path: Path) -> None:
    src = tmp_path / "src"
    (src / "images").mkdir(parents=True)
    (src / "labels").mkdir()
    # orphan image without label
    (src / "images" / "only.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    dest = tmp_path / "dest"
    result = import_local_yolo_tree(
        src,
        dest,
        split="train",
        dry_run=True,
        license_record={"license_name": "TEST"},
    )
    assert result["copied_pairs"] == 0
    assert result["skipped_no_label"] == 1


def test_local_import_copies_pairs(tmp_path: Path) -> None:
    src = tmp_path / "src"
    (src / "images").mkdir(parents=True)
    (src / "labels").mkdir()
    (src / "images" / "a.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (src / "labels" / "a.txt").write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")
    dest = tmp_path / "dest"
    result = import_local_yolo_tree(
        src,
        dest,
        split="val",
        board_id_prefix="boardX",
        dry_run=False,
        license_record={"license_name": "CC-BY-4.0", "source_name": "fixture"},
    )
    assert result["copied_pairs"] == 1
    assert (dest / "val" / "images" / "a.png").exists()
    assert (dest / "val" / "labels" / "a.txt").exists()
    assert (dest / "boards.json").exists()
    assert (dest / "IMPORT_LEDGER.json").exists()


def test_class_remap_led_to_other() -> None:
    names = ["resistor", "capacitor", "LED", "connector"]
    id_map = build_id_map(names)
    # resistor→1, capacitor→2, LED→7 other, connector→4
    assert id_map[0] == 1
    assert id_map[1] == 2
    assert id_map[2] == 7
    assert id_map[3] == 4
    text, kept, dropped = remap_label_text("2 0.5 0.5 0.1 0.1\n", id_map)
    assert kept == 1 and dropped == 0
    assert text.startswith("7 ")


def test_board_id_from_roboflow_stem() -> None:
    assert board_id_from_stem("boardA_jpg.rf.abc123") == "rf-boardA_jpg"
    assert board_id_from_stem("plain") == "rf-plain"


def test_board_id_from_kaggle_stem() -> None:
    assert board_id_from_kaggle_stem("00001__1024__0___1648") == "kaggle-board-00001"
    assert board_id_from_kaggle_stem("ArduinoMega_Bottom") == "kaggle-ArduinoMega"
    assert board_id_from_kaggle_stem("PCBA_101") == "kaggle-PCBA_101"


def test_kaggle_22_class_aliases_cover_ontology() -> None:
    names = [
        "battery",
        "button",
        "buzzer",
        "capacitor",
        "clock",
        "connector",
        "diode",
        "display",
        "fuse",
        "heatsink",
        "ic",
        "inductor",
        "led",
        "pads",
        "pins",
        "potentiometer",
        "relay",
        "resistor",
        "switch",
        "transducer",
        "transformer",
        "transistor",
    ]
    id_map = build_id_map(names)
    assert len(id_map) == 22
    assert id_map[names.index("ic")] == 0
    assert id_map[names.index("resistor")] == 1
    assert NAME_ALIASES["battery"] == "other"


def test_roboflow_export_import_remaps(tmp_path: Path) -> None:
    export = tmp_path / "export"
    for split_name, dest_split in (("train", "train"), ("valid", "val"), ("test", "test")):
        (export / split_name / "images").mkdir(parents=True)
        (export / split_name / "labels").mkdir(parents=True)
        stem = f"board1_jpg.rf.{dest_split}hash"
        (export / split_name / "images" / f"{stem}.jpg").write_bytes(b"\xff\xd8\xff")
        # class 0 = resistor in source yaml below
        (export / split_name / "labels" / f"{stem}.txt").write_text("0 0.5 0.5 0.2 0.2\n", encoding="utf-8")
    (export / "data.yaml").write_text(
        "names: ['resistor', 'LED']\nnc: 2\n",
        encoding="utf-8",
    )
    dest = tmp_path / "dest"
    result = import_roboflow_yolo_export(export, dest, dry_run=False, clear_dest_splits=True)
    assert result["copied_pairs"] == 3
    # remapped resistor → class 1
    lbl = (dest / "train" / "labels").glob("*.txt")
    content = next(lbl).read_text(encoding="utf-8")
    assert content.startswith("1 ")
    assert (dest / "PROVENANCE.json").exists()
    assert (dest / "boards.json").exists()


def test_datasheet_extract_denied_for_viewer(
    client: TestClient, db_session: Session, admin_user: User
) -> None:
    from app.modules.auth.service import AuthService

    auth = AuthService(db_session)
    viewer = auth.create_user(
        actor=admin_user,
        email="viewer8c@test.local",
        password="ViewerPass12!",
        role="VIEWER",
        full_name="Viewer 8C",
    )
    db_session.commit()
    svc = ComponentIdentificationService(db_session)
    component = svc.register_component(part_number="8C-AUTH", manufacturer_name="Acme", is_synthetic_fixture=True)
    db_session.commit()
    token = create_access_token(user_id=viewer.id, role="VIEWER", email=viewer.email)
    res = client.post(
        f"/api/v1/components/{component.id}/datasheets/extract-text",
        json={"text": "Manufacturer: Acme\nPart Number: 8C-AUTH\n"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 403


def test_assistant_dataset_coverage_tool(db_session: Session) -> None:
    from app.modules.agent.tools import AssistantTools

    tools = AssistantTools(db_session)
    out = tools.get_dataset_coverage()
    assert out["ok"] is True
    assert "overall_status" in out["data"]
    assert out["evidence"]
