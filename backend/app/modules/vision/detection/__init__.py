"""Detection model interfaces — YOLO optional; demo never invents PCB classes."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from app.core.config import Settings
from app.modules.vision.inference_profile import (
    InferenceProfile,
    apply_profile,
    load_profile,
)
from app.modules.vision.schemas import BoundingBox, DetectionBox, DetectionResult, PCB_CLASSES


class BaseDetectionModel(ABC):
    name: str = "base"

    @abstractmethod
    def load(self) -> None: ...

    @abstractmethod
    def predict(self, image_path: Path) -> DetectionResult: ...

    @property
    @abstractmethod
    def is_ready(self) -> bool: ...


class DemoDetectionModel(BaseDetectionModel):
    """Demonstration mode: pipeline runs, returns zero detections.

    Does not invent PCB component boxes. Labelled clearly in result.mode.
    """

    name = "demo_no_weights"

    def __init__(self, message: str | None = None) -> None:
        self._message = message or (
            "Demonstration mode: no PCB-trained YOLO weights configured "
            "(VISION_YOLO_WEIGHTS). Generic COCO weights are not used as PCB detection. "
            "Zero detections returned — nothing invented."
        )
        self._loaded = True

    def load(self) -> None:
        self._loaded = True

    @property
    def is_ready(self) -> bool:
        return self._loaded

    def predict(self, image_path: Path) -> DetectionResult:
        _ = image_path
        return DetectionResult(
            detections=[],
            model_name=self.name,
            model_version="demo-0",
            mode="demo",
            inference_ms=0.0,
            message=self._message,
            provenance={
                "weights": None,
                "license_note": "No third-party detection weights loaded",
                "pcb_validated": False,
            },
        )


class YOLODetectionModel(BaseDetectionModel):
    """Ultralytics YOLO wrapper — loads only an existing local weights file."""

    name = "yolo_pcb"

    def __init__(
        self,
        weights_path: str,
        *,
        device: str = "cpu",
        conf: float = 0.25,
        iou: float = 0.45,
        imgsz: int = 416,
        class_names: list[str] | None = None,
    ) -> None:
        self.weights_path = Path(weights_path)
        self.device = device
        self.conf = conf
        self.iou = iou
        self.imgsz = imgsz
        self.class_names = class_names or list(PCB_CLASSES)
        self._model: Any = None

    def load(self) -> None:
        if not self.weights_path.exists():
            raise FileNotFoundError(
                f"YOLO weights not found at {self.weights_path}. "
                "Set VISION_YOLO_WEIGHTS to a local PCB-trained .pt file. "
                "Weights are never downloaded automatically."
            )
        try:
            from ultralytics import YOLO  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "ultralytics is not installed. Install optionally for training/inference: "
                "pip install ultralytics"
            ) from exc
        self._model = YOLO(str(self.weights_path))

    @property
    def is_ready(self) -> bool:
        return self._model is not None

    def predict(self, image_path: Path) -> DetectionResult:
        if self._model is None:
            self.load()
        assert self._model is not None
        start = time.perf_counter()
        results = self._model.predict(
            source=str(image_path),
            conf=self.conf,
            iou=self.iou,
            imgsz=self.imgsz,
            device=self.device,
            verbose=False,
        )
        elapsed = (time.perf_counter() - start) * 1000.0
        detections: list[DetectionBox] = []
        if results:
            r0 = results[0]
            names = getattr(r0, "names", None) or {i: n for i, n in enumerate(self.class_names)}
            boxes = getattr(r0, "boxes", None)
            if boxes is not None:
                for box in boxes:
                    xyxy = box.xyxy[0].tolist()
                    cls_id = int(box.cls[0].item()) if box.cls is not None else 0
                    conf = float(box.conf[0].item()) if box.conf is not None else 0.0
                    label = names.get(cls_id, self.class_names[cls_id] if cls_id < len(self.class_names) else "other")
                    detections.append(
                        DetectionBox(
                            detection_class=str(label),
                            confidence=conf,
                            box=BoundingBox(x1=xyxy[0], y1=xyxy[1], x2=xyxy[2], y2=xyxy[3]),
                            class_source="yolo_weights",
                        )
                    )
        return DetectionResult(
            detections=detections,
            model_name=self.name,
            model_version=self.weights_path.name,
            mode="custom_weights",
            inference_ms=elapsed,
            message="Inference from local PCB weights. Not chemical identification.",
            provenance={
                "weights": str(self.weights_path),
                "device": self.device,
                "conf": self.conf,
                "iou": self.iou,
                "pcb_validated": True,  # caller still responsible for dataset provenance
                "license_note": "Use only weights you are licensed to run",
                "imgsz": self.imgsz,
            },
        )


class ModelRegistry:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._model: BaseDetectionModel | None = None

    def _resolved_weights_path(self) -> str:
        """Env path first; else local active.pt (demo if missing).

        When ``VISION_DATASET_DIR`` is the default ``./data/vision``, also
        try repo-root ``data/vision`` so uvicorn from ``backend/`` finds
        Phase 8D ``active.pt``. Explicit overrides (tests / operators)
        stay isolated — no silent cross-dir fallback.
        """
        configured = (self.settings.vision_yolo_weights or "").strip()
        if configured and Path(configured).exists():
            return configured

        raw_dir = (self.settings.vision_dataset_dir or "./data/vision").strip() or "./data/vision"
        configured_dir = Path(raw_dir)
        active = configured_dir / "weights" / "active.pt"
        if active.is_file():
            return str(active.resolve())

        defaultish = raw_dir.replace("\\", "/") in {"./data/vision", "data/vision"}
        if defaultish:
            repo_vision = Path(__file__).resolve().parents[5] / "data" / "vision"
            for candidate in (
                Path("data/vision/weights/active.pt"),
                Path("../data/vision/weights/active.pt"),
                repo_vision / "weights" / "active.pt",
            ):
                if candidate.is_file():
                    return str(candidate.resolve())
        return ""

    def get_model(self) -> BaseDetectionModel:
        if self._model is not None:
            return self._model
        weights = self._resolved_weights_path()
        profile = self._inference_profile()
        if weights:
            model: BaseDetectionModel = YOLODetectionModel(
                weights,
                device=self.settings.vision_yolo_device,
                # Low floor — profile post-filters accepted vs review
                conf=profile.model_conf_floor,
                iou=profile.nms_iou,
                imgsz=int(profile.imgsz or 416),
            )
            model.load()
            self._model = model
            return model
        demo = DemoDetectionModel()
        demo.load()
        self._model = demo
        return demo

    def _vision_root(self) -> Path:
        raw = (self.settings.vision_dataset_dir or "./data/vision").strip() or "./data/vision"
        p = Path(raw)
        if p.exists():
            return p
        repo = Path(__file__).resolve().parents[5] / "data" / "vision"
        return repo if repo.exists() else p

    def _inference_profile(self) -> InferenceProfile:
        name = (self.settings.vision_inference_profile or "precision_v1").strip()
        return load_profile(self._vision_root(), name)

    def describe(self) -> dict[str, Any]:
        model = self.get_model()
        weights = self._resolved_weights_path()
        configured = (self.settings.vision_yolo_weights or "").strip()
        profile = self._inference_profile()
        return {
            "active_model": model.name,
            "ready": model.is_ready,
            "weights_configured": bool(configured or weights),
            "weights_exist": bool(weights and Path(weights).exists()),
            "weights_path": weights or None,
            "device": self.settings.vision_yolo_device,
            "confidence_threshold": profile.global_confidence,
            "iou_threshold": profile.nms_iou,
            "inference_profile": profile.to_dict(),
            "classes": list(PCB_CLASSES),
            "demo_mode": isinstance(model, DemoDetectionModel),
            "note": (
                "Generic pretrained COCO YOLO is not treated as validated PCB detection. "
                "Set VISION_YOLO_WEIGHTS or place a PCB-trained checkpoint at "
                "data/vision/weights/active.pt. Demo fallback returns no fabricated detections. "
                "Inference profile post-filters for precision; detections are not confirmed identities."
            ),
        }


class DetectionService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.registry = ModelRegistry(settings)

    def run(self, image_path: Path) -> DetectionResult:
        model = self.registry.get_model()
        result = model.predict(image_path)
        profile = self.registry._inference_profile()

        # Normalize to relative boxes for profile filters when absolute pixel coords
        raw: list[dict[str, Any]] = []
        for det in result.detections:
            if not det.box.valid():
                continue
            raw.append(
                {
                    "class": det.detection_class,
                    "box": [det.box.x1, det.box.y1, det.box.x2, det.box.y2],
                    "confidence": float(det.confidence),
                    "class_source": det.class_source,
                }
            )
        split = apply_profile(raw, profile)
        max_n = self.settings.vision_max_detections
        # Prefer accepted; append review band so uncertain dets are preserved
        ordered = split["accepted"] + split["review"]
        out: list[DetectionBox] = []
        for row in ordered[:max_n]:
            x1, y1, x2, y2 = row["box"]
            out.append(
                DetectionBox(
                    detection_class=str(row["class"]),
                    confidence=float(row["confidence"]),
                    box=BoundingBox(x1=x1, y1=y1, x2=x2, y2=y2),
                    class_source=str(row.get("class_source") or "yolo_weights"),
                    display_tier=str(row.get("display_tier") or "accepted"),
                    threshold_applied=float(row.get("threshold_applied") or profile.global_confidence),
                )
            )
        result.detections = out
        result.provenance = {
            **(result.provenance or {}),
            "inference_profile": profile.name,
            "inference_profile_detail": {
                "global_confidence": profile.global_confidence,
                "class_confidence": profile.class_confidence,
                "nms_iou": profile.nms_iou,
                "duplicate_iou": profile.duplicate_iou,
                "review_conf_floor": profile.review_conf_floor,
                "selected_on": profile.selected_on,
                "selection_criterion": profile.selection_criterion,
            },
            "accepted_count": len(split["accepted"]),
            "review_count": len(split["review"]),
            "note": (
                "Visual class detection is not confirmed component identity. "
                "Material composition is never inferred from the image alone."
            ),
        }
        result.message = (
            f"{result.message} Profile={profile.name}: "
            f"{len(split['accepted'])} accepted, {len(split['review'])} uncertain-for-review."
        )
        return result
