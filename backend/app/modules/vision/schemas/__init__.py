"""Vision result schemas (in-memory + API-aligned)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


PCB_CLASSES = [
    "integrated_circuit",
    "resistor",
    "capacitor",
    "inductor",
    "connector",
    "diode",
    "transistor",
    "other",
]


@dataclass
class BoundingBox:
    x1: float
    y1: float
    x2: float
    y2: float

    def as_dict(self) -> dict[str, float]:
        return {"x1": self.x1, "y1": self.y1, "x2": self.x2, "y2": self.y2}

    def width(self) -> float:
        return max(0.0, self.x2 - self.x1)

    def height(self) -> float:
        return max(0.0, self.y2 - self.y1)

    def valid(self) -> bool:
        return self.x2 > self.x1 and self.y2 > self.y1


@dataclass
class DetectionBox:
    detection_class: str
    confidence: float
    box: BoundingBox
    class_source: str = "model"
    # Phase 8F: accepted = above profile threshold; review = uncertain band
    display_tier: str = "accepted"
    threshold_applied: float | None = None


@dataclass
class DetectionResult:
    detections: list[DetectionBox] = field(default_factory=list)
    model_name: str = "none"
    model_version: str = "unconfigured"
    mode: str = "demo"
    inference_ms: float = 0.0
    message: str = ""
    provenance: dict[str, Any] = field(default_factory=dict)


@dataclass
class OCRObservation:
    raw_text: str | None
    normalized_text: str | None
    confidence: float | None
    recognition_status: str
    text_regions: list[dict[str, Any]] = field(default_factory=list)
    engine: str = "none"
