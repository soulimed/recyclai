"""Image validation and preprocessing (preserves original; writes separate artifacts)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
MIN_SIDE = 32
MAX_SIDE_DEFAULT = 2048


@dataclass
class PreprocessResult:
    processed_path: Path
    meta: dict[str, Any]


def validate_image(path: Path) -> dict[str, Any]:
    if not path.exists() or not path.is_file():
        raise ValueError("Image file not found")
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported image format: {suffix}")
    try:
        with Image.open(path) as img:
            img.verify()
        with Image.open(path) as img:
            width, height = img.size
            mode = img.mode
            fmt = img.format
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"Invalid image file: {exc}") from exc
    if width < MIN_SIDE or height < MIN_SIDE:
        raise ValueError(f"Image too small ({width}x{height}); minimum side {MIN_SIDE}px")
    return {
        "width": width,
        "height": height,
        "mode": mode,
        "format": fmt,
        "size_bytes": path.stat().st_size,
        "extension": suffix,
    }


def preprocess_image(
    source: Path,
    dest: Path,
    *,
    max_side: int = MAX_SIDE_DEFAULT,
    enhance_contrast: bool = True,
    denoise: bool = True,
) -> PreprocessResult:
    """Create a processed copy; never overwrite `source`."""
    meta = validate_image(source)
    with Image.open(source) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode not in {"RGB", "L"}:
            img = img.convert("RGB")
        elif img.mode == "L":
            img = img.convert("RGB")

        width, height = img.size
        scale = 1.0
        longest = max(width, height)
        if longest > max_side:
            scale = max_side / float(longest)
            new_size = (max(1, int(width * scale)), max(1, int(height * scale)))
            img = img.resize(new_size, Image.Resampling.LANCZOS)

        if denoise:
            img = img.filter(ImageFilter.MedianFilter(size=3))
        if enhance_contrast:
            img = ImageEnhance.Contrast(img).enhance(1.15)

        # Optional mild sharpening for OCR crops later
        img = ImageEnhance.Sharpness(img).enhance(1.05)

        dest.parent.mkdir(parents=True, exist_ok=True)
        img.save(dest, format="PNG")
        out_w, out_h = img.size

    meta.update(
        {
            "processed_width": out_w,
            "processed_height": out_h,
            "scale": scale,
            "orientation_corrected": True,
            "contrast_enhanced": enhance_contrast,
            "denoised": denoise,
            "artifact": str(dest),
            "original_preserved": True,
        }
    )
    return PreprocessResult(processed_path=dest, meta=meta)


def try_perspective_normalize(image: Image.Image) -> Image.Image:
    """Placeholder for optional perspective correction — returns input unchanged without OpenCV warp."""
    return image
