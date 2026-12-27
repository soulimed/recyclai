"""CV/OCR/matching evaluation — Phase 4A/7C.

No accuracy claims without labelled data. Demo mode stays separate from real inference.
"""

from app.modules.vision.evaluation.metrics import (
    confidence_calibration,
    evaluate_component_matching,
    evaluate_detections,
    evaluate_ocr,
    image_id_of,
    iou_box,
    mean_average_precision,
    mean_average_precision_coco,
)

__all__ = [
    "confidence_calibration",
    "evaluate_component_matching",
    "evaluate_detections",
    "evaluate_ocr",
    "image_id_of",
    "iou_box",
    "mean_average_precision",
    "mean_average_precision_coco",
]
