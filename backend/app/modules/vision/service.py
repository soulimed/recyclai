"""PCB vision orchestrator — Phase 4A."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from PIL import Image, ImageDraw
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings, get_settings
from app.db.models import (
    ComponentDetection,
    OCRRecognitionStatus,
    OCRResult,
    PCBImageAnalysis,
    UploadedFile,
    VisionProcessingStatus,
)
from app.modules.vision.classification import normalize_detection_class
from app.modules.vision.cropping import crop_detection
from app.modules.vision.dataset import DATASET_VERSION, dataset_statistics, ensure_dataset_layout, validate_dataset
from app.modules.vision.detection import DetectionService, ModelRegistry
from app.modules.vision.ocr import OCRService
from app.modules.vision.preprocessing import preprocess_image, validate_image
from app.modules.vision.schemas import BoundingBox


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class VisionAnalysisService:
    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.detection = DetectionService(self.settings)
        self.ocr = OCRService(
            enabled=self.settings.vision_ocr_enabled,
            lang=self.settings.vision_ocr_lang,
        )
        self.artifact_root = Path(self.settings.vision_artifact_dir).resolve()
        self.artifact_root.mkdir(parents=True, exist_ok=True)
        ensure_dataset_layout(Path(self.settings.vision_dataset_dir))

    def list_models(self) -> dict:
        return ModelRegistry(self.settings).describe()

    def dataset_stats(self) -> dict:
        return dataset_statistics(Path(self.settings.vision_dataset_dir))

    def validate_dataset(self) -> dict:
        return validate_dataset(Path(self.settings.vision_dataset_dir))

    def get_analysis(self, analysis_id: UUID) -> PCBImageAnalysis | None:
        return self.db.scalar(
            select(PCBImageAnalysis)
            .where(PCBImageAnalysis.id == analysis_id)
            .options(
                joinedload(PCBImageAnalysis.detections).joinedload(ComponentDetection.ocr_results),
                joinedload(PCBImageAnalysis.detections).joinedload(ComponentDetection.matches),
                joinedload(PCBImageAnalysis.detections).joinedload(ComponentDetection.reviews),
                joinedload(PCBImageAnalysis.source_file),
            )
        )

    def list_analyses(self, *, limit: int = 50, offset: int = 0) -> tuple[list[PCBImageAnalysis], int]:
        rows = list(
            self.db.scalars(
                select(PCBImageAnalysis).order_by(PCBImageAnalysis.created_at.desc())
            ).all()
        )
        return rows[offset : offset + limit], len(rows)

    def analyze_uploaded_file(self, source_file_id: UUID, *, analysis_id: UUID | None = None) -> PCBImageAnalysis:
        uploaded = self.db.get(UploadedFile, source_file_id)
        if uploaded is None:
            raise ValueError("Uploaded file not found")
        source = Path(uploaded.stored_path)
        if not source.exists():
            # Try relative to upload dir
            alt = Path(self.settings.upload_dir) / uploaded.stored_path
            source = alt if alt.exists() else source
        if not source.exists():
            raise ValueError(f"Source image missing on disk: {uploaded.stored_path}")

        validate_image(source)

        pcb = PCBImageAnalysis(
            id=uuid.uuid4(),
            analysis_id=analysis_id or uploaded.analysis_id,
            source_file_id=uploaded.id,
            processing_status=VisionProcessingStatus.preprocessing,
            dataset_version=DATASET_VERSION,
        )
        self.db.add(pcb)
        self.db.commit()

        try:
            out_dir = self.artifact_root / str(pcb.id)
            out_dir.mkdir(parents=True, exist_ok=True)
            processed = preprocess_image(source, out_dir / "processed.png")
            pcb.processed_image_path = str(processed.processed_path)
            pcb.image_meta = processed.meta
            pcb.processing_status = VisionProcessingStatus.detecting
            self.db.commit()

            det_result = self.detection.run(processed.processed_path)
            pcb.model_version = det_result.model_version
            pcb.mode = det_result.mode
            pcb.message = det_result.message
            pcb.inference_ms = det_result.inference_ms
            meta = dict(pcb.image_meta or {})
            meta["inference_provenance"] = det_result.provenance
            pcb.image_meta = meta
            pcb.processing_status = VisionProcessingStatus.ocr if det_result.detections else VisionProcessingStatus.completed
            self.db.commit()

            detection_rows: list[ComponentDetection] = []
            for idx, det in enumerate(det_result.detections):
                box = det.box
                crop_path = out_dir / "crops" / f"det_{idx:03d}.png"
                crop_detection(processed.processed_path, box, crop_path)
                tier = getattr(det, "display_tier", "accepted") or "accepted"
                # DETECTED = above profile threshold; REQUIRES_REVIEW = uncertain band.
                # Neither status is a confirmed component identity.
                id_status = "REQUIRES_REVIEW" if tier == "review" else "DETECTED"
                bbox = box.as_dict()
                bbox["display_tier"] = tier
                if getattr(det, "threshold_applied", None) is not None:
                    bbox["threshold_applied"] = det.threshold_applied
                row = ComponentDetection(
                    id=uuid.uuid4(),
                    pcb_analysis_id=pcb.id,
                    detection_class=normalize_detection_class(det.detection_class),
                    bounding_box=bbox,
                    detection_confidence=float(det.confidence),
                    crop_path=str(crop_path),
                    class_source=det.class_source,
                    identification_status=id_status,
                )
                self.db.add(row)
                self.db.flush()
                detection_rows.append(row)

                ocr_obs = self.ocr.recognize(crop_path)
                status = OCRRecognitionStatus(ocr_obs.recognition_status)
                self.db.add(
                    OCRResult(
                        id=uuid.uuid4(),
                        detection_id=row.id,
                        raw_text=ocr_obs.raw_text,
                        normalized_text=ocr_obs.normalized_text,
                        ocr_confidence=ocr_obs.confidence,
                        recognition_status=status,
                        text_regions=ocr_obs.text_regions,
                        engine=ocr_obs.engine,
                    )
                )

            overlay = out_dir / "overlay.png"
            self._draw_overlay(processed.processed_path, detection_rows, overlay)
            pcb.overlay_image_path = str(overlay)
            pcb.processing_status = (
                VisionProcessingStatus.demo if det_result.mode == "demo" else VisionProcessingStatus.completed
            )
            pcb.completed_at = _now()
            if det_result.mode == "demo":
                pcb.message = det_result.message
            self.db.commit()
        except Exception as exc:  # noqa: BLE001
            pcb.processing_status = VisionProcessingStatus.failed
            pcb.message = str(exc)
            pcb.completed_at = _now()
            self.db.commit()
            raise

        return self.get_analysis(pcb.id)  # type: ignore[return-value]

    def analyze_image_path(
        self,
        path: Path,
        *,
        original_filename: str,
        analysis_id: UUID | None = None,
    ) -> PCBImageAnalysis:
        """Store a copy via upload table then analyze (for direct multipart API)."""
        from app.db.models import Analysis, AnalysisStatus, FileKind, UploadStatus
        from app.modules.ingestion.bootstrap import ensure_default_project
        from app.modules.ingestion.hashing import sha256_file
        import shutil

        validate_image(path)
        project = ensure_default_project(self.db)
        shell = Analysis(
            id=uuid.uuid4(),
            project_id=project.id,
            title=f"PCB vision {original_filename}",
            status=AnalysisStatus.completed,
            input_type="pcb_image",
        )
        self.db.add(shell)
        self.db.flush()
        upload_root = Path(self.settings.upload_dir).resolve()
        upload_root.mkdir(parents=True, exist_ok=True)
        file_id = uuid.uuid4()
        dest = upload_root / f"{file_id.hex}_{Path(original_filename).name}"
        shutil.copy2(path, dest)
        uploaded = UploadedFile(
            id=file_id,
            analysis_id=shell.id,
            original_filename=original_filename,
            sanitized_filename=dest.name,
            stored_path=str(dest),
            content_type="image/png",
            detected_content_type="image/png",
            size_bytes=dest.stat().st_size,
            sha256=sha256_file(dest),
            file_kind=FileKind.pcb_image,
            status=UploadStatus.completed,
        )
        self.db.add(uploaded)
        self.db.commit()
        return self.analyze_uploaded_file(uploaded.id, analysis_id=analysis_id or shell.id)

    def _draw_overlay(self, image_path: Path, detections: list[ComponentDetection], dest: Path) -> None:
        with Image.open(image_path) as img:
            draw = ImageDraw.Draw(img)
            for det in detections:
                box = det.bounding_box or {}
                xy = [box.get("x1", 0), box.get("y1", 0), box.get("x2", 0), box.get("y2", 0)]
                tier = (box.get("display_tier") if isinstance(box, dict) else None) or "accepted"
                # Accepted=red, uncertain review=amber — never implies identity confirmed
                outline = (245, 158, 11) if tier == "review" else (220, 50, 50)
                draw.rectangle(xy, outline=outline, width=2)
                label = f"{det.detection_class} {det.detection_confidence:.2f} [{det.identification_status}]"
                draw.text((xy[0] + 2, xy[1] + 2), label, fill=(255, 255, 0))
            dest.parent.mkdir(parents=True, exist_ok=True)
            img.save(dest, format="PNG")
