"""Roboflow-oriented wrappers around the shared YOLO export importer."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.modules.vision.dataset.yolo_export_import import (
    board_id_from_stem,
    discover_splits,
    find_data_yaml,
    import_yolo_export,
    resolve_export_root,
)


def import_roboflow_yolo_export(
    export_root: Path,
    dest_root: Path,
    *,
    dry_run: bool = False,
    license_record: dict[str, Any] | None = None,
    board_prefix: str = "rf-pcbboard",
    write_provenance: bool = True,
    clear_dest_splits: bool = False,
) -> dict[str, Any]:
    provenance = {
        "schema_version": "recyclai-vision-provenance-v1",
        "dataset_version": "pcb-board-component-v2",
        "title": "pcb-board-component (Roboflow Universe, pcbboard, version 2)",
        "license": "CC-BY-4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "rights_holder": "pcbboard (via Roboflow Universe)",
        "source_url": "https://universe.roboflow.com/pcbboard/pcb-board-component/dataset/2",
        "collection_method": "Roboflow Universe export (YOLOv8)",
        "annotator": "pcbboard / Roboflow Universe contributors (as published)",
        "annotation_tool": "Roboflow",
        "notes": (
            "Imported under CC BY 4.0 with attribution when that license is confirmed on Universe. "
            "LED → RECYCLAI other. Board ids from .rf. stem. Do not claim general PCB accuracy."
        ),
        "restrictions": [
            "Attribute CC BY 4.0 as required",
            "Keep the same board_id in only one of train/val/test",
        ],
    }
    return import_yolo_export(
        export_root,
        dest_root,
        dry_run=dry_run,
        license_record=license_record
        or {
            "license_name": "CC-BY-4.0",
            "license_url": "https://creativecommons.org/licenses/by/4.0/",
            "source_name": "pcbboard/pcb-board-component v2",
            "source_url": "https://universe.roboflow.com/pcbboard/pcb-board-component/dataset/2",
        },
        board_id_fn=lambda s: board_id_from_stem(s, prefix=board_prefix),
        board_id_rule="prefix before .rf. in Roboflow filename (augmentation-aware)",
        write_provenance=write_provenance,
        clear_dest_splits=clear_dest_splits,
        provenance=provenance,
        kind="roboflow_yolo_export",
    )


__all__ = [
    "board_id_from_stem",
    "discover_splits",
    "find_data_yaml",
    "import_roboflow_yolo_export",
    "resolve_export_root",
]
