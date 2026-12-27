"""High-resolution / tiled YOLO inference helpers — no training, local weights only."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.modules.vision.evaluation.metrics import iou_box
from app.modules.vision.schemas import PCB_CLASSES


@dataclass
class TileSpec:
    x0: int
    y0: int
    x1: int
    y1: int


def make_tiles(width: int, height: int, *, tile: int, overlap: float) -> list[TileSpec]:
    """Axis-aligned overlapping tiles in pixel coords (inclusive-exclusive style for crop)."""
    stride = max(1, int(tile * (1.0 - overlap)))
    tiles: list[TileSpec] = []
    y = 0
    while True:
        x = 0
        y1 = min(height, y + tile)
        y0 = max(0, y1 - tile) if y1 == height and height > tile else y
        while True:
            x1 = min(width, x + tile)
            x0 = max(0, x1 - tile) if x1 == width and width > tile else x
            tiles.append(TileSpec(x0=x0, y0=y0, x1=x1, y1=y1))
            if x1 >= width:
                break
            x += stride
        if y1 >= height:
            break
        y += stride
    # Deduplicate identical tiles
    uniq: list[TileSpec] = []
    seen: set[tuple[int, int, int, int]] = set()
    for t in tiles:
        key = (t.x0, t.y0, t.x1, t.y1)
        if key not in seen:
            seen.add(key)
            uniq.append(t)
    return uniq


def _cname(cls_id: int) -> str:
    if 0 <= cls_id < len(PCB_CLASSES):
        return PCB_CLASSES[cls_id]
    return str(cls_id)


def nms_global(preds: list[dict[str, Any]], iou_thr: float) -> list[dict[str, Any]]:
    kept: list[dict[str, Any]] = []
    for pred in sorted(preds, key=lambda p: float(p.get("confidence") or 0), reverse=True):
        suppress = False
        for other in kept:
            if pred.get("class") != other.get("class"):
                continue
            if iou_box(pred["box"], other["box"]) >= iou_thr:
                suppress = True
                break
        if not suppress:
            kept.append(pred)
    return kept


def predict_image(
    model: Any,
    image_path: Path,
    *,
    imgsz: int,
    conf: float = 0.01,
    iou: float = 0.7,
    device: str = "cpu",
) -> list[dict[str, Any]]:
    """Full-frame predict; boxes normalized to full image [0,1]."""
    results = model.predict(
        source=str(image_path),
        imgsz=imgsz,
        conf=conf,
        iou=iou,
        device=device,
        verbose=False,
    )
    preds: list[dict[str, Any]] = []
    if not results:
        return preds
    boxes = results[0].boxes
    if boxes is None or not len(boxes):
        return preds
    for i in range(len(boxes)):
        x1, y1, x2, y2 = (float(v) for v in boxes.xyxyn[i].tolist())
        preds.append(
            {
                "class": _cname(int(boxes.cls[i].item())),
                "box": [x1, y1, x2, y2],
                "confidence": float(boxes.conf[i].item()),
                "source": "full",
            }
        )
    return preds


def predict_tiled(
    model: Any,
    image_path: Path,
    *,
    imgsz: int,
    tile_px: int,
    overlap: float = 0.2,
    conf: float = 0.01,
    iou: float = 0.7,
    merge_iou: float = 0.5,
    device: str = "cpu",
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run overlapping tiles; map boxes to full-image normalized coords; merge duplicates."""
    from PIL import Image

    with Image.open(image_path) as im:
        im = im.convert("RGB")
        w, h = im.size
        tiles = make_tiles(w, h, tile=tile_px, overlap=overlap)
        raw: list[dict[str, Any]] = []
        t0 = time.perf_counter()
        for ti, tile in enumerate(tiles):
            crop = im.crop((tile.x0, tile.y0, tile.x1, tile.y1))
            # Temporary in-memory path via bytes is awkward for ultralytics; use save to tmp
            import tempfile

            with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
                crop_path = Path(tmp.name)
            crop.save(crop_path, format="JPEG", quality=95)
            try:
                results = model.predict(
                    source=str(crop_path),
                    imgsz=imgsz,
                    conf=conf,
                    iou=iou,
                    device=device,
                    verbose=False,
                )
            finally:
                crop_path.unlink(missing_ok=True)
            if not results or results[0].boxes is None:
                continue
            boxes = results[0].boxes
            tw = max(1, tile.x1 - tile.x0)
            th = max(1, tile.y1 - tile.y0)
            for i in range(len(boxes)):
                # xyxy in tile pixel space
                bx1, by1, bx2, by2 = (float(v) for v in boxes.xyxy[i].tolist())
                # map to full-image normalized
                gx1 = (tile.x0 + bx1) / w
                gy1 = (tile.y0 + by1) / h
                gx2 = (tile.x0 + bx2) / w
                gy2 = (tile.y0 + by2) / h
                raw.append(
                    {
                        "class": _cname(int(boxes.cls[i].item())),
                        "box": [
                            max(0.0, min(1.0, gx1)),
                            max(0.0, min(1.0, gy1)),
                            max(0.0, min(1.0, gx2)),
                            max(0.0, min(1.0, gy2)),
                        ],
                        "confidence": float(boxes.conf[i].item()),
                        "source": f"tile_{ti}",
                        "tile": {"x0": tile.x0, "y0": tile.y0, "x1": tile.x1, "y1": tile.y1},
                    }
                )
        elapsed = time.perf_counter() - t0
    merged = nms_global(raw, merge_iou)
    meta = {
        "image_wh": [w, h],
        "tile_px": tile_px,
        "overlap": overlap,
        "n_tiles": len(tiles),
        "raw_preds": len(raw),
        "merged_preds": len(merged),
        "seconds": elapsed,
    }
    return merged, meta
