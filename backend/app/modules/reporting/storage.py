"""Report file storage under upload_dir/reports (never overwrites DB source values)."""

from __future__ import annotations

import uuid
from pathlib import Path

from app.core.config import Settings, get_settings


class ReportFileStorage:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.root = Path(self.settings.upload_dir).resolve() / "reports"
        self.root.mkdir(parents=True, exist_ok=True)

    def path_for(self, report_id: uuid.UUID, extension: str) -> Path:
        safe_ext = extension if extension.startswith(".") else f".{extension}"
        folder = self.root / str(report_id)
        folder.mkdir(parents=True, exist_ok=True)
        return folder / f"report{safe_ext}"

    def write_bytes(self, path: Path, data: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def relative_path(self, path: Path) -> str:
        try:
            return str(path.relative_to(Path(self.settings.upload_dir).resolve()))
        except ValueError:
            return str(path)

    def absolute_from_relative(self, stored_path: str) -> Path:
        root = Path(self.settings.upload_dir).resolve()
        candidate = (root / stored_path).resolve()
        if not str(candidate).startswith(str(root)):
            raise ValueError("Invalid report path")
        return candidate
