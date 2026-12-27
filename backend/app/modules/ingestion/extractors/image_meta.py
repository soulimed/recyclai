"""PCB image metadata via Pillow."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from app.modules.ingestion.errors import IngestionError
from app.modules.ingestion.extractors.base import ExtractionResult


def extract_image_metadata(path: Path) -> ExtractionResult:
    try:
        with Image.open(path) as image:
            width, height = image.size
            fmt = image.format or "UNKNOWN"
            mode = image.mode
            dpi = image.info.get("dpi")
            return ExtractionResult(
                extractor="pillow",
                image_width=width,
                image_height=height,
                text_preview=f"{fmt} {width}x{height} mode={mode}",
                ocr_required=False,
                extra={
                    "format": fmt,
                    "mode": mode,
                    "dpi": dpi,
                },
            )
    except Exception as exc:  # noqa: BLE001
        raise IngestionError(f"Failed to read image metadata: {exc}") from exc
