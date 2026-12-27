# PROJECT-STATUS — RECYCLAI

**Current phase:** Phase 8J — Dataset remediation & training readiness (no training; awaiting approval)  
**Last updated:** 2026-12-27  
**GitHub:** https://github.com/soulimed/recyclai (push in progress / enabled by owner request)

## Completed

### Phases 0 → 8B
Platform through datasheet extraction, evidence quality, and empty-dataset tooling.

### Phase 8C
- [x] Kaggle consolidated import + quality gates PASSED
- [x] Installed torch CPU + ultralytics in project venv (`requirements-vision.txt`)
- [x] Baseline train from-scratch (`yolov8n.yaml`, 3 epochs, fraction 0.25) — **no silent .pt download**
- [x] Frozen baseline at `data/vision/weights/pcb_baseline_8c_best.pt`
- [x] Held-out test evaluation reported (honest near-zero mAP ≈ 0.0005)
- [x] Inference registry + demo fallback

### Phase 8D
- [x] Baseline audit + class-imbalance analysis (`qa-reports/phase8d/AUDIT-BASELINE.md`)
- [x] Hardware-aware CPU train: warm-start local 8C, imgsz 416, batch 2, 30 epochs, fraction 1.0
- [x] Held-out comparison: test mAP50 **0.0658 > 0.0005** → promoted `active.pt`
- [x] 8C baseline retained for comparison
- [x] Reports, registry, training guide, promotion tests
- [x] Registry path fix so `active.pt` resolves when API runs from `backend/`

### Phase 8E
- [x] Per-class P/R/F1/AP + confusion / FP-FN analysis (no training)
- [x] Visual TP/FP/FN/wrong-class galleries
- [x] R/C/inductor deep-dive; 22→8 mapping; imbalance; leakage risks
- [x] Prioritized improvement plan (`qa-reports/phase8e/`)
- [x] 8C/8D checkpoints and reports preserved

### Phase 8F
- [x] No retraining; 8C/8D/`active.pt` unchanged
- [x] Val-only threshold/NMS sweep → `precision_v1` (conf=0.40)
- [x] FP analysis + figures; generalization/bias notes
- [x] One-shot held-out test: precision **0.51 → 0.66** (recall trade-off)
- [x] Inference profile integration + uncertain review band
- [x] Frontend: confidence display; DETECTED vs REQUIRES_REVIEW vs confirmed

### Phase 8G
- [x] Per-class reliability (baseline vs precision_v1) on held-out test
- [x] Board-level metrics + style summary (91 boards)
- [x] Detection coverage (usable / uncertain / missed) — not confused with precision
- [x] Review workflow + BOM/materials gate audit
- [x] Safeguards (leakage PASS; imbalance confirmed; style risks suspected)
- [x] Report: `qa-reports/phase8g/GENERALIZATION-RELIABILITY-REPORT.md`

### Phase 8H
- [x] OCR exact-match → REQUIRES_REVIEW only (no auto-IDENTIFIED)
- [x] Human confirm records reviewer/timestamp/evidence; BOM/materials require human_reviewed
- [x] Inference coverage: val-selected **imgsz 640** (test usable **3.2% → 5.2%**)
- [x] Tiled inference exploratory only (not promoted)
- [x] Checkpoints unchanged; no training

## Deferred
- [ ] Push to https://github.com/soulimed/recyclai

## Pending (next)
- **Await approval** — do not start training
- Optional: full-val tiled study / GPU; external boards; further coverage work
- Upstream license legal review before redistribution/commercial claims

## Test / train results
- Dataset quality: **PASSED**
- Phase 8C held-out mAP50 ≈ **0.0005**
- Phase 8D held-out mAP50 ≈ **0.0658** (promoted)
- Phase 8E Ultra mAP50 @416 ≈ **0.077**; operating-point recall ≈ **0.07** (FN-dominated)
- Phase 8F test precision **0.66** (`precision_v1`) vs **0.51** baseline profile
- Phase 8G usable coverage @416 ≈ **3.2%**; missed ≈ **93.4%**
- Phase 8H usable coverage @640 ≈ **5.2%**; missed ≈ **88.8%** (modest gain, no train)
- Reports: `qa-reports/phase8d/` … `phase8h/`
