"""Local filesystem storage abstraction."""

from __future__ import annotations

import uuid
from pathlib import Path

from app.core.config import Settings


class LocalFileStorage:
    """Stores uploads under a configurable root directory."""

    def __init__(self, settings: Settings) -> None:
        self.root = Path(settings.upload_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def build_path(self, analysis_id: uuid.UUID, file_id: uuid.UUID, extension: str) -> Path:
        folder = self.root / str(analysis_id)
        folder.mkdir(parents=True, exist_ok=True)
        safe_ext = extension if extension.startswith(".") else f".{extension}" if extension else ""
        return folder / f"{file_id}{safe_ext}"

    def write_bytes(self, path: Path, data: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def delete(self, path: Path) -> None:
        if path.exists() and path.is_file():
            path.unlink()

    def relative_path(self, path: Path) -> str:
        try:
            return str(path.relative_to(self.root))
        except ValueError:
            return str(path)
