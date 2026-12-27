"""OCR for component crops — PaddleOCR optional; never invent characters."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageEnhance, ImageOps

from app.modules.vision.schemas import OCRObservation

_NON_MARKING = re.compile(r"[^A-Za-z0-9\-\./+]+")
_WS = re.compile(r"\s+")


def normalize_marking_text(raw: str | None) -> str | None:
    if raw is None:
        return None
    text = _WS.sub(" ", raw.strip())
    if not text:
        return None
    # Keep alphanumerics and common marking separators; do not invent missing chars
    cleaned = _NON_MARKING.sub("", text.upper().replace(" ", ""))
    return cleaned or None


def classify_ocr_status(raw: str | None, confidence: float | None) -> str:
    if raw is None or not str(raw).strip():
        return "NO_TEXT_FOUND"
    if confidence is None:
        return "UNREADABLE"
    if confidence >= 0.75 and normalize_marking_text(raw):
        return "CONFIRMED_TEXT"
    if confidence >= 0.35:
        return "LOW_CONFIDENCE_TEXT"
    return "UNREADABLE"


def _prepare_ocr_variants(crop_path: Path) -> list[Image.Image]:
    with Image.open(crop_path) as img:
        base = img.convert("L")
        variants = [
            base,
            ImageOps.autocontrast(base),
            ImageEnhance.Contrast(base).enhance(1.5),
        ]
        return [v.copy() for v in variants]


class OCRService:
    def __init__(self, *, enabled: bool = True, lang: str = "en") -> None:
        self.enabled = enabled
        self.lang = lang
        self._engine: Any = None
        self._engine_name = "none"

    def _ensure_engine(self) -> bool:
        if not self.enabled:
            return False
        if self._engine is not None:
            return True
        try:
            from paddleocr import PaddleOCR  # type: ignore

            # show_log/use_angle_cls vary by version — keep kwargs minimal
            self._engine = PaddleOCR(use_angle_cls=True, lang=self.lang, show_log=False)
            self._engine_name = "paddleocr"
            return True
        except Exception:
            self._engine = None
            self._engine_name = "unavailable"
            return False

    def recognize(self, crop_path: Path) -> OCRObservation:
        if not crop_path.exists():
            return OCRObservation(
                raw_text=None,
                normalized_text=None,
                confidence=None,
                recognition_status="NO_TEXT_FOUND",
                engine=self._engine_name,
            )
        if not self._ensure_engine():
            return OCRObservation(
                raw_text=None,
                normalized_text=None,
                confidence=None,
                recognition_status="UNAVAILABLE",
                engine=self._engine_name or "unavailable",
                text_regions=[],
            )

        best_text: str | None = None
        best_conf: float | None = None
        regions: list[dict[str, Any]] = []
        try:
            # Prefer original crop path for PaddleOCR file API
            result = self._engine.ocr(str(crop_path), cls=True)
            lines = result[0] if result else None
            if lines:
                texts = []
                confs = []
                for item in lines:
                    # item: [box, (text, conf)]
                    if not item or len(item) < 2:
                        continue
                    box, pair = item[0], item[1]
                    text, conf = pair[0], float(pair[1])
                    if text is None or not str(text).strip():
                        continue
                    texts.append(str(text))
                    confs.append(conf)
                    regions.append({"box": box, "text": text, "confidence": conf})
                if texts:
                    best_text = " ".join(texts)
                    best_conf = sum(confs) / len(confs)
        except Exception:
            return OCRObservation(
                raw_text=None,
                normalized_text=None,
                confidence=None,
                recognition_status="UNREADABLE",
                engine=self._engine_name,
            )

        status = classify_ocr_status(best_text, best_conf)
        return OCRObservation(
            raw_text=best_text,
            normalized_text=normalize_marking_text(best_text),
            confidence=best_conf,
            recognition_status=status,
            text_regions=regions,
            engine=self._engine_name,
        )
