"""Map external YOLO class ids onto RECYCLAI dataset.yaml names — never invent labels."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

# Canonical RECYCLAI names (must match data/vision/dataset.yaml)
RECYCLAI_NAMES: list[str] = [
    "integrated_circuit",
    "resistor",
    "capacitor",
    "inductor",
    "connector",
    "diode",
    "transistor",
    "other",
]

# Source name (lowercased, normalized) → RECYCLAI name
# Includes Kaggle consolidated 22-class ontology (non-core types → other).
NAME_ALIASES: dict[str, str] = {
    "integrated_circuit": "integrated_circuit",
    "ic": "integrated_circuit",
    "chip": "integrated_circuit",
    "resistor": "resistor",
    "capacitor": "capacitor",
    "cap": "capacitor",
    "inductor": "inductor",
    "connector": "connector",
    "diode": "diode",
    "transistor": "transistor",
    "led": "other",  # no dedicated LED class in RECYCLAI ontology
    "leds": "other",
    "other": "other",
    "unknown": "other",
    # Kaggle consolidated (aryanstein) extras → other (honest collapse, not new science)
    "battery": "other",
    "button": "other",
    "buzzer": "other",
    "clock": "other",
    "display": "other",
    "fuse": "other",
    "heatsink": "other",
    "pads": "other",
    "pins": "other",
    "potentiometer": "other",
    "relay": "other",
    "switch": "other",
    "transducer": "other",
    "transformer": "other",
}


def _normalize(name: str) -> str:
    return name.strip().lower().replace("-", "_").replace(" ", "_")


def load_names_from_yaml(path: Path) -> list[str]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    names = data.get("names")
    if isinstance(names, dict):
        return [str(names[k]) for k in sorted(names, key=lambda x: int(x))]
    if isinstance(names, list):
        return [str(n) for n in names]
    raise ValueError(f"No names list in {path}")


def build_id_map(source_names: list[str], target_names: list[str] | None = None) -> dict[int, int]:
    """Map source class id → target class id. Unmapped names raise."""
    target = target_names or RECYCLAI_NAMES
    target_index = {_normalize(n): i for i, n in enumerate(target)}
    mapping: dict[int, int] = {}
    unmapped: list[str] = []
    for src_id, raw in enumerate(source_names):
        key = _normalize(raw)
        dest_name = NAME_ALIASES.get(key)
        if dest_name is None:
            unmapped.append(raw)
            continue
        dest_id = target_index.get(_normalize(dest_name))
        if dest_id is None:
            unmapped.append(raw)
            continue
        mapping[src_id] = dest_id
    if unmapped:
        raise ValueError(f"Unmapped source classes (add aliases or refuse import): {unmapped}")
    return mapping


def remap_label_text(text: str, id_map: dict[int, int]) -> tuple[str, int, int]:
    """Rewrite YOLO label lines. Returns (new_text, kept_boxes, dropped_boxes)."""
    kept = 0
    dropped = 0
    out_lines: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        parts = stripped.split()
        try:
            src_cls = int(float(parts[0]))
        except (ValueError, IndexError):
            dropped += 1
            continue
        if src_cls not in id_map:
            dropped += 1
            continue
        parts[0] = str(id_map[src_cls])
        out_lines.append(" ".join(parts))
        kept += 1
    return ("\n".join(out_lines) + ("\n" if out_lines else ""), kept, dropped)


def remap_report(source_names: list[str], id_map: dict[int, int]) -> dict[str, Any]:
    return {
        "source_names": source_names,
        "target_names": RECYCLAI_NAMES,
        "id_map": {str(k): v for k, v in sorted(id_map.items())},
        "mapped": [
            {"source_id": i, "source_name": source_names[i], "target_id": id_map[i], "target_name": RECYCLAI_NAMES[id_map[i]]}
            for i in sorted(id_map)
        ],
    }
