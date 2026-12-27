# Phase 8E — Prioritized improvement plan

No training in this phase. Ranked by measured failure modes.

## P1. Raise effective resolution for tiny objects (train/infer imgsz ≥640; multi-scale or SAHI/tiling at inference)

**Why:** Resistor/capacitor dominate GT but have tiny median area (R=0.0002, C=0.0003 of image). Recall is 0.047/0.010 — FN-dominated.

**Expected signal:** Largest lift in R/C recall and mAP50 if compute allows

**Depends on:** GPU or much longer CPU budget; no annotation fabrication

## P2. Address class imbalance (class weights / focal loss / controlled oversampling of minority boards; do not invent boxes)

**Why:** Inductor has only 325 boxes corpus-wide and test recall 0.000 with 51 FN / 0 TP.

**Expected signal:** Inductor/diode/connector AP recovery without harming IC

**Depends on:** Training experiment (Phase 8F+)

## P3. Revisit 22→8 mapping: split high-volume `other` subtypes (LED, switch, battery) OR train multi-label / hierarchical head; keep RECYCLAI product ontology via post-map

**Why:** `other` has high FP (71) and mixed semantics from 16 collapsed source types.

**Expected signal:** Lower FP on `other`; cleaner confusion matrix

**Depends on:** Decision on product ontology vs detector ontology

## P4. Confidence / NMS calibration for dense PCBs (raise conf for display; class-aware NMS; soft-NMS)

**Why:** Overall pred boxes >> useful TPs; IC FP≈TP (101 FP vs 98 TP). Cross-class confusions present.

**Expected signal:** Higher precision at operating point; better UX without retraining

**Depends on:** Eval sweep only (can do before next train)

## P5. Authorized local pretrained backbone (COCO yolov8n.pt) only if explicitly approved — still offline-copied, never silent hub pull

**Why:** 8C from-scratch + 8D warm-start from weak 8C still underfits visual features on CPU schedule

**Expected signal:** Faster convergence / higher floor mAP on same data

**Depends on:** Explicit operator authorization + local file

## P6. Annotation audit on FN-heavy R/C images (missing/loose boxes) — fix only verified errors; never fabricate for metrics

**Why:** Mixed upstream annotators; inconsistent resolutions; quality gates check integrity not box tightness

**Expected signal:** Reduced label noise; clearer learning target

**Depends on:** Human review budget

## P7. External held-out boards (different camera/lighting) for generalization claim; keep current test for model selection only once used for 8D promote

**Why:** Board-id leakage repaired, but multi-source style shift and filename-board inference remain generalization risks

**Expected signal:** Honest external mAP; avoid overfitting narrative to repaired internal test

**Depends on:** New authorized images
