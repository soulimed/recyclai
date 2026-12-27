"""Ingestion orchestration service."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings, get_settings
from app.db.models import (
    Analysis,
    AnalysisStatus,
    ExtractedDocumentMetadata,
    FileKind,
    IngestionJob,
    IngestionJobStatus,
    UploadedFile,
    UploadStatus,
)
from app.modules.ingestion.bootstrap import ensure_default_project
from app.modules.ingestion.errors import IngestionError, NotFoundError, ValidationError
from app.modules.ingestion.extractors import (
    extract_component_reference,
    extract_csv_bom,
    extract_excel_bom,
    extract_image_metadata,
    extract_pdf,
)
from app.modules.ingestion.hashing import sha256_bytes
from app.modules.ingestion.storage import LocalFileStorage
from app.modules.ingestion.validation import validate_upload


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class IngestionService:
    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.storage = LocalFileStorage(self.settings)
        self.max_size_bytes = self.settings.max_upload_size_mb * 1024 * 1024

    def create_analysis(
        self,
        *,
        title: str,
        input_type: str = "mixed",
        notes: str | None = None,
        project_id: uuid.UUID | None = None,
    ) -> Analysis:
        if project_id is None:
            project = ensure_default_project(self.db)
            project_id = project.id
        analysis = Analysis(
            id=uuid.uuid4(),
            project_id=project_id,
            title=title.strip(),
            input_type=input_type.strip() or "mixed",
            notes=notes,
            status=AnalysisStatus.pending,
        )
        self.db.add(analysis)
        self.db.commit()
        self.db.refresh(analysis)
        return analysis

    def get_analysis(self, analysis_id: uuid.UUID) -> Analysis:
        analysis = self.db.scalar(
            select(Analysis)
            .where(Analysis.id == analysis_id)
            .options(joinedload(Analysis.uploaded_files))
        )
        if analysis is None:
            raise NotFoundError(f"Analysis {analysis_id} not found.")
        return analysis

    def list_analysis_files(self, analysis_id: uuid.UUID) -> list[UploadedFile]:
        self.get_analysis(analysis_id)
        rows = self.db.scalars(
            select(UploadedFile)
            .where(
                UploadedFile.analysis_id == analysis_id,
                UploadedFile.status != UploadStatus.deleted,
            )
            .options(
                joinedload(UploadedFile.extracted_metadata),
                joinedload(UploadedFile.ingestion_jobs),
            )
            .order_by(UploadedFile.created_at.desc())
        ).unique().all()
        return list(rows)

    def list_uploads(self, *, analysis_id: uuid.UUID | None = None) -> list[UploadedFile]:
        stmt = (
            select(UploadedFile)
            .where(UploadedFile.status != UploadStatus.deleted)
            .options(
                joinedload(UploadedFile.extracted_metadata),
                joinedload(UploadedFile.ingestion_jobs),
            )
        )
        if analysis_id is not None:
            stmt = stmt.where(UploadedFile.analysis_id == analysis_id)
        stmt = stmt.order_by(UploadedFile.created_at.desc())
        return list(self.db.scalars(stmt).unique().all())

    def get_upload(self, file_id: uuid.UUID) -> UploadedFile:
        row = self.db.scalar(
            select(UploadedFile)
            .where(UploadedFile.id == file_id)
            .options(
                joinedload(UploadedFile.extracted_metadata),
                joinedload(UploadedFile.ingestion_jobs),
            )
        )
        if row is None or row.status == UploadStatus.deleted:
            raise NotFoundError(f"Upload {file_id} not found.")
        return row

    def delete_upload(self, file_id: uuid.UUID) -> None:
        row = self.get_upload(file_id)
        path = Path(self.storage.root) / row.stored_path
        self.storage.delete(path)
        row.status = UploadStatus.deleted
        self.db.commit()

    def ingest_bytes(
        self,
        *,
        analysis_id: uuid.UUID,
        filename: str,
        content_type: str | None,
        data: bytes,
    ) -> UploadedFile:
        analysis = self.get_analysis(analysis_id)
        file_id = uuid.uuid4()
        header = data[:64]

        uploaded = UploadedFile(
            id=file_id,
            analysis_id=analysis.id,
            original_filename=filename,
            sanitized_filename="",
            stored_path="",
            content_type=(content_type or "application/octet-stream").split(";")[0].strip(),
            detected_content_type="",
            size_bytes=len(data),
            sha256="",
            file_kind=FileKind.unknown,
            status=UploadStatus.validating,
        )
        self.db.add(uploaded)
        self.db.flush()

        job = IngestionJob(
            id=uuid.uuid4(),
            uploaded_file_id=file_id,
            status=IngestionJobStatus.running,
            started_at=_now_iso(),
        )
        self.db.add(job)
        self.db.flush()

        try:
            result = validate_upload(
                filename=filename,
                declared_content_type=content_type,
                size_bytes=len(data),
                header=header,
                max_size_bytes=self.max_size_bytes,
            )
            digest = sha256_bytes(data)
            duplicate = self.db.scalar(
                select(UploadedFile).where(
                    UploadedFile.analysis_id == analysis.id,
                    UploadedFile.sha256 == digest,
                    UploadedFile.status.notin_([UploadStatus.failed, UploadStatus.deleted]),
                    UploadedFile.id != file_id,
                )
            )

            dest = self.storage.build_path(analysis.id, file_id, result.extension)
            self.storage.write_bytes(dest, data)

            uploaded.sanitized_filename = result.sanitized_filename
            uploaded.detected_content_type = result.detected_content_type
            uploaded.file_kind = result.file_kind
            uploaded.sha256 = digest
            uploaded.stored_path = self.storage.relative_path(dest)
            uploaded.status = UploadStatus.stored

            if duplicate is not None:
                uploaded.status = UploadStatus.duplicate
                uploaded.duplicate_of_id = duplicate.id
                uploaded.error_message = f"Duplicate of file {duplicate.id}"
                job.status = IngestionJobStatus.completed
                job.finished_at = _now_iso()
                self.db.commit()
                self.db.refresh(uploaded)
                return uploaded

            uploaded.status = UploadStatus.processing
            self.db.flush()

            extraction = self._extract(result.file_kind, dest, data)
            meta = ExtractedDocumentMetadata(
                id=uuid.uuid4(),
                uploaded_file_id=file_id,
                extractor=extraction.extractor,
                page_count=extraction.page_count,
                row_count=extraction.row_count,
                column_count=extraction.column_count,
                image_width=extraction.image_width,
                image_height=extraction.image_height,
                text_preview=extraction.text_preview,
                ocr_required=extraction.ocr_required,
                normalized_reference=extraction.normalized_reference,
                extra=extraction.extra or None,
            )
            self.db.add(meta)
            uploaded.status = UploadStatus.completed
            job.status = IngestionJobStatus.completed
            job.finished_at = _now_iso()
            self.db.commit()
            self.db.refresh(uploaded)
            return uploaded
        except (ValidationError, IngestionError) as exc:
            uploaded.status = UploadStatus.failed
            uploaded.error_message = exc.message
            job.status = IngestionJobStatus.failed
            job.error_message = exc.message
            job.finished_at = _now_iso()
            self.db.commit()
            self.db.refresh(uploaded)
            raise
        except Exception as exc:  # noqa: BLE001
            uploaded.status = UploadStatus.failed
            uploaded.error_message = str(exc)
            job.status = IngestionJobStatus.failed
            job.error_message = str(exc)
            job.finished_at = _now_iso()
            self.db.commit()
            self.db.refresh(uploaded)
            raise IngestionError(str(exc)) from exc

    def ingest_component_reference(self, *, analysis_id: uuid.UUID, reference: str) -> UploadedFile:
        text = reference.strip()
        if not text:
            raise ValidationError("Component reference is empty.")
        payload = text.encode("utf-8")
        return self.ingest_bytes(
            analysis_id=analysis_id,
            filename="component_reference.txt",
            content_type="text/plain",
            data=payload,
        )

    def _extract(self, kind: FileKind, path: Path, data: bytes):
        if kind == FileKind.pdf:
            return extract_pdf(path)
        if kind == FileKind.excel_bom:
            return extract_excel_bom(path)
        if kind == FileKind.csv_bom:
            return extract_csv_bom(path)
        if kind == FileKind.pcb_image:
            return extract_image_metadata(path)
        if kind == FileKind.component_ref:
            return extract_component_reference(text=data.decode("utf-8", errors="replace"))
        raise IngestionError(f"No extractor for file kind {kind}.")
