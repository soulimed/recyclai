# Phase 8D — Inference smoke

**Date:** 2026-12-19

## Model load

- `ModelRegistry` with default `VISION_DATASET_DIR=./data/vision` resolves `data/vision/weights/active.pt` from repo root when cwd is `backend/`.
- Explicit empty dataset dirs still force **demo** (no fabricated boxes).

## Predict (Ultralytics, offline)

- Checkpoint: `active.pt` (promoted 8D, 6 209 194 bytes)
- Sample: `data/vision/test/images/button12.jpg`
- Result: **9** boxes with labels + confidences preserved (example: `other conf=0.993`)

## Product rules unchanged

- Demo fallback available when weights absent.
- Component identity is not taken from visual class alone (matching / OCR / human review paths remain).
- Material composition is never inferred from the image alone.
