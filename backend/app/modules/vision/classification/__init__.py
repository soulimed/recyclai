"""Component class labels from detectors — no chemical identification."""

from __future__ import annotations

from app.modules.vision.schemas import PCB_CLASSES


def normalize_detection_class(label: str) -> str:
    cleaned = label.strip().lower().replace(" ", "_").replace("-", "_")
    aliases = {
        "ic": "integrated_circuit",
        "chip": "integrated_circuit",
        "mcu": "integrated_circuit",
        "res": "resistor",
        "cap": "capacitor",
        "ind": "inductor",
        "conn": "connector",
        "led": "diode",
        "bjt": "transistor",
        "mosfet": "transistor",
    }
    mapped = aliases.get(cleaned, cleaned)
    return mapped if mapped in PCB_CLASSES else "other"
