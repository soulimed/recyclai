# Phase 8J — Training readiness report

**Generated:** 2026-12-19T12:57:55.809347+00:00

## Verdict

**Not ready to train yet.** Foundations improved (evaluator fixed, preprocess spec proposed, source allow-list drafted, taxonomy proposal, small-object plan). Blocking items remain: license clearances, annotation review for incomplete sources, approved pretrained weights.

Checkpoints/dataset unchanged: **True**

## Recommended training foundation (pending approval)

1. Train only on **APPROVED_FOR_TRAINING** families (currently `pcba`) plus any sources cleared after review.
2. Use shared preprocess `detection_preprocess_v1` (raw RGB+EXIF) for train/eval/serve.
3. Prefer authorized pretrained backbone — not 8C scratch weights.
4. Target small objects via imgsz≥640 + mosaic/multi-scale; tiled infer later.
5. Adopt hierarchical taxonomy proposal or keep 8-class with `other` out of primary KPI.
6. Evaluate with image_id-aware metrics + per-image NMS only.
7. Require an external never-seen board set before any generalization claim.

## Completion checklist

- [x] Per-source quality assessed
- [x] Incomplete annotations identified (heuristics + visuals)
- [x] Preprocessing differences documented + val comparison
- [x] Evaluation methodology corrected
- [x] Small-object strategy proposed
- [x] Training blueprint available
- [x] Checkpoints/original data unchanged

**Awaiting explicit approval before Phase 9 / any training.**

