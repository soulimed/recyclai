"""Secure upload validation (extension + MIME sniffing + size)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.db.models import FileKind
from app.modules.ingestion.errors import ValidationError

ALLOWED_EXTENSIONS: dict[str, FileKind] = {
    ".pdf": FileKind.pdf,
    ".xlsx": FileKind.excel_bom,
    ".csv": FileKind.csv_bom,
    ".png": FileKind.pcb_image,
    ".jpg": FileKind.pcb_image,
    ".jpeg": FileKind.pcb_image,
    ".webp": FileKind.pcb_image,
    ".txt": FileKind.component_ref,
}

ALLOWED_MIME_BY_KIND: dict[FileKind, set[str]] = {
    FileKind.pdf: {"application/pdf"},
    FileKind.excel_bom: {
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/zip",
        "application/octet-stream",
    },
    FileKind.csv_bom: {"text/csv", "text/plain", "application/csv", "application/octet-stream"},
    FileKind.pcb_image: {"image/png", "image/jpeg", "image/webp", "application/octet-stream"},
    FileKind.component_ref: {"text/plain", "text/csv", "application/octet-stream"},
}

UNSAFE_NAME = re.compile(r"[^\w.\- ()\[\]]+", re.UNICODE)


@dataclass(frozen=True)
class ValidationResult:
    file_kind: FileKind
    detected_content_type: str
    sanitized_filename: str
    extension: str


def sanitize_filename(name: str) -> str:
    base = name.rsplit("/", 1)[-1].rsplit("\\", 1)[-1].strip() or "upload.bin"
    cleaned = UNSAFE_NAME.sub("_", base)
    return cleaned[:200]


def sniff_content_type(header: bytes) -> str:
    if header.startswith(b"%PDF"):
        return "application/pdf"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if header[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if header.startswith(b"RIFF") and header[8:12] == b"WEBP":
        return "image/webp"
    if header[:2] == b"PK":
        # xlsx is a zip container
        return "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    # Text-ish
    try:
        header.decode("utf-8")
        sample = header.decode("utf-8", errors="ignore")
        if "," in sample or ";" in sample or "\t" in sample:
            return "text/csv"
        return "text/plain"
    except Exception:
        return "application/octet-stream"


def extension_of(filename: str) -> str:
    name = filename.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    if "." not in name:
        return ""
    return "." + name.rsplit(".", 1)[-1].lower()


def validate_upload(
    *,
    filename: str,
    declared_content_type: str | None,
    size_bytes: int,
    header: bytes,
    max_size_bytes: int,
    allow_component_ref_text: bool = False,
) -> ValidationResult:
    if size_bytes <= 0:
        raise ValidationError("Empty files are not allowed.")
    if size_bytes > max_size_bytes:
        raise ValidationError(
            f"File exceeds maximum size of {max_size_bytes // (1024 * 1024)} MB."
        )

    ext = extension_of(filename)
    if not ext or ext not in ALLOWED_EXTENSIONS:
        raise ValidationError(
            f"Unsupported file extension '{ext or '(none)'}'. "
            f"Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}."
        )

    file_kind = ALLOWED_EXTENSIONS[ext]
    detected = sniff_content_type(header[:64])
    declared = (declared_content_type or "").split(";")[0].strip().lower() or "application/octet-stream"

    # Extension vs magic-byte consistency
    if file_kind == FileKind.pdf and detected != "application/pdf":
        raise ValidationError("File content is not a valid PDF (magic-byte mismatch).")
    if file_kind == FileKind.pcb_image and not detected.startswith("image/"):
        raise ValidationError("File content is not a recognized image (magic-byte mismatch).")
    if file_kind == FileKind.excel_bom and not (
        detected.startswith("application/vnd.openxmlformats") or detected == "application/zip"
    ):
        raise ValidationError("File content is not a valid Excel .xlsx package.")
    if file_kind == FileKind.csv_bom and detected not in {"text/csv", "text/plain", "application/octet-stream"}:
        raise ValidationError("File content does not look like CSV/text.")
    if file_kind == FileKind.component_ref and detected not in {
        "text/plain",
        "text/csv",
        "application/octet-stream",
    }:
        if not allow_component_ref_text:
            raise ValidationError("Component reference must be plain text.")

    allowed_mimes = ALLOWED_MIME_BY_KIND[file_kind]
    if declared not in allowed_mimes and declared != detected:
        # Reject clearly wrong declared MIME (e.g. image/png for a .pdf name)
        if declared.startswith("image/") and file_kind == FileKind.pdf:
            raise ValidationError("Declared MIME type does not match PDF content.")
        if declared == "application/pdf" and file_kind != FileKind.pdf:
            raise ValidationError("Declared MIME type does not match file kind.")

    return ValidationResult(
        file_kind=file_kind,
        detected_content_type=detected,
        sanitized_filename=sanitize_filename(filename),
        extension=ext,
    )
