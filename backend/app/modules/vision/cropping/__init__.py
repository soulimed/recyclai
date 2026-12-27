"""Crop detected regions from images."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from app.modules.vision.schemas import BoundingBox


def crop_detection(
    image_path: Path,
    box: BoundingBox,
    dest: Path,
    *,
    padding: int = 2,
) -> Path:
    with Image.open(image_path) as img:
        w, h = img.size
        x1 = max(0, int(box.x1) - padding)
        y1 = max(0, int(box.y1) - padding)
        x2 = min(w, int(box.x2) + padding)
        y2 = min(h, int(box.y2) + padding)
        if x2 <= x1 or y2 <= y1:
            raise ValueError("Invalid crop bounds")
        crop = img.crop((x1, y1, x2, y2))
        dest.parent.mkdir(parents=True, exist_ok=True)
        crop.save(dest, format="PNG")
    return dest
