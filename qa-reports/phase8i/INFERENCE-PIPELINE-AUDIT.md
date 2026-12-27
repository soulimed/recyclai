# Phase 8I — Inference pipeline audit

**Generated:** 2026-12-19T12:39:14.138439+00:00

## End-to-end flow

1. Original upload
2. validate_image
3. preprocess_image → processed.png (contrast/denoise/sharpen; max_side 2048)
4. DetectionService.run(processed.png)
5. YOLO predict(imgsz=profile.imgsz, conf=model_conf_floor, iou=nms_iou)
6. Ultralytics letterbox inside predict; boxes returned in original (processed) pixel space then used as-is
7. apply_profile → accepted / review tiers
8. class names from model.names (trained on remapped 8-class yaml)
9. evaluation scripts typically run on raw dataset images (no production preprocess)

## Findings

### `prod_vs_train_preprocess` — confirmed (severity: medium)

Production VisionService runs MedianFilter + contrast 1.15 + sharpness 1.05 before YOLO. Training and Phase 8E–8H eval scripts use raw dataset images. This is a train/serve skew for the app path; eval metrics are on raw images.

### `eval_image_id` — confirmed (severity: medium)

evaluate_detections() matches predictions to GT by class+IoU only — it does not require the same image_id. Coverage helpers in 8G/8H DO group by image_id. This can make reported recall slightly higher than usable coverage when normalized boxes coincide across images (observed empirically on 8H test: recall 5.66% vs usable 5.23%). Not the cause of ~89% misses.

### `letterbox` — likely_ok (severity: low)

Ultralytics handles letterbox + coordinate restore internally; eval uses xyxyn normalized to original image — consistent with GT YOLO labels.

### `class_index` — likely_ok (severity: low)

dataset.yaml names order matches PCB_CLASSES / RECYCLAI_NAMES; training used remapped labels.

### `rgb_bgr` — likely_ok (severity: low)

Ultralytics loads via its own pipeline (RGB). PIL preprocess converts to RGB. No OpenCV BGR path in detection.

### `dual_threshold` — confirmed (severity: medium)

precision_v1: model_conf_floor=0.01, global_confidence=0.4, review_conf_floor=0.15, imgsz=640. Accepted-tier filtering deliberately suppresses recall to raise precision — not a bug, but explains low usable coverage vs raw model capacity.

### `nms` — suspected (severity: low-medium)

Profile NMS IoU=0.4, duplicate_iou=0.8. Dense SMD grids can lose neighbors if IoU high; evidence incomplete without per-image NMS ablation (not run in 8I — no config optimization).

### `global_apply_profile_nms` — confirmed (severity: low)

Phase 8H _score_run applies NMS across the entire prediction list (all images). Because boxes are normalized, distant images can theoretically suppress each other. Production applies profile per single image — safer. 8I train metrics apply per-image.


## Recall vs usable coverage

Recall = TP / (TP + FN). TP = accepted-tier prediction matched to a same-class GT box at IoU ≥ 0.5 (greedy). FN = GT boxes with no such accepted match. Review-band predictions do not create TPs in this definition.

Usable coverage = (# GT boxes matched by an accepted-tier same-class pred at IoU≥0.5) / (# GT boxes). Same numerator/denominator construction as recall when both use accepted-only matching.

When both metrics use accepted-only matching, usable_pct ≈ 100 × recall. They differ if (a) uncertain/review matches are counted in a broader 'detected' rate, (b) different conf thresholds or NMS, or (c) per-image vs micro-averaged reporting. Phase 8G/8H usable% and recall are designed to align for accepted tier; residual gaps are floating-point / TP count implementation details in evaluate_detections vs coverage walker.

Empirical check (test @640 precision_v1): recall=0.05664830841856806, usable_pct=5.2321007081038555 (ratio usable/gt vs recall should be ≈1 when both use accepted-only matching).

## Evaluator vs application

- Evaluation scripts (8E–8H): raw `data/vision/*/images` → Ultralytics predict → xyxyn vs YOLO labels.
- Application: upload → **processed.png** (denoise/contrast/sharpen) → same YOLO wrapper.
- Class mapping: trained 8-class names; no runtime 22-class remap.
- Coordinate space: predictions and crops are in processed-image pixels; GT eval is independent.
