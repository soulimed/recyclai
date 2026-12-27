# Phase 8J — Preprocessing consistency

**Generated:** 2026-12-19T12:57:55.809347+00:00

## Current paths

| Stage | Pipeline |
|---|---|
| Training (8C/8D) | Ultralytics loads file → internal letterbox @ imgsz; **no** MedianFilter/contrast/sharpen |
| Val/test eval scripts | Raw dataset images → YOLO letterbox |
| Production (`VisionService`) | `preprocess_image`: EXIF→RGB→max_side 2048→MedianFilter→contrast 1.15→sharpen 1.05 → YOLO letterbox |

## Val-only comparison (precision_v1)

- Images (raw): 91; processed: 91; skipped tiny: 1
- Raw F1 / P / R / usable%: 0.08517699115044249 / 0.5273972602739726 / 0.04632972322503008 / 4.632972322503008
- Processed F1 / P / R / usable%: 0.08264004437049362 / 0.5283687943262412 / 0.04482551143200963 / 4.482551143200963
- **Selected for shared spec:** `tie_prefer_raw_for_consistency`
- Production default changed: **False**

## Shared specification

Written to `data/vision/preprocessing_spec_v1.json` (proposed). Adopt in production only after approval — prefer raw RGB+EXIF for detection.

