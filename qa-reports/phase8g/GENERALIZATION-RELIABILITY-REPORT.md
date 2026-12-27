# Phase 8G — Generalization, Detection Coverage & Reliability Audit

**Generated:** 2026-12-19T12:18:31.731918+00:00
**Weights:** `pcb_improved_8d_best.pt` (unchanged)
**Profiles:** `baseline_v1` vs `precision_v1` — **no threshold re-tuning**; test is held-out evaluation only
**Checkpoints unchanged:** True

## Executive summary

- On held-out **test**, precision_v1 raises precision (**0.509 → 0.657**) while cutting recall (**0.055 → 0.036**).
- **Detection coverage** (GT matched by an accepted box) is low: **3.2%** usable under precision_v1 (baseline 5.1%). **93.4%** of annotated components get no detection at all.
- Precision must not be read as coverage: the model accepts few boxes, so many boards/classes look “precise” while missing most parts.
- Classes with sparse-precision warnings (few accepted preds): none.
- Classes with GT but zero accepted preds: ['inductor', 'diode', 'transistor'].
- Board-style gaps persist (PCBA vs tiled/named boards). Board-id leakage: **PASS** after Phase 8C repair.
- Review workflow safeguards: **pass** with one caveat (automatic OCR exact-match can set IDENTIFIED without human confirm).
- **Confidence in the detector for general PCB use: low.** Suitable only as a candidate proposer with mandatory human review.

## Comparison — held-out test

| Profile | Precision | Recall | F1 | TP | FP | FN | Accepted | Uncertain | Usable cov% | Missed% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline_v1 | 0.5090252707581228 | 0.05546813532651455 | 0.10003547357218873 | 141 | 136 | 2401 | 277 | 217 | 5.11 | 93.04 |
| precision_v1 | 0.6571428571428571 | 0.03619197482297404 | 0.0686055182699478 | 92 | 48 | 2450 | 140 | 335 | 3.23 | 93.43 |

## Per-class reliability (test, precision_v1)

| Class | GT | Acc | Unc | TP | FP | FN | P | R | F1 | Flags |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| integrated_circuit | 404 | 94 | 124 | 64 | 30 | 340 | 0.6808510638297872 | 0.15841584158415842 | 0.2570281124497992 | — |
| resistor | 748 | 23 | 110 | 14 | 9 | 734 | 0.6086956521739131 | 0.01871657754010695 | 0.03631647211413749 | — |
| capacitor | 732 | 6 | 54 | 3 | 3 | 729 | 0.5 | 0.004098360655737705 | 0.008130081300813009 | — |
| inductor | 51 | 0 | 0 | 0 | 0 | 51 | None | 0.0 | None | zero_acc |
| connector | 198 | 4 | 6 | 1 | 3 | 197 | 0.25 | 0.005050505050505051 | 0.009900990099009903 | — |
| diode | 67 | 0 | 1 | 0 | 0 | 67 | None | 0.0 | None | zero_acc |
| transistor | 76 | 0 | 10 | 0 | 0 | 76 | None | 0.0 | None | zero_acc |
| other | 266 | 13 | 30 | 10 | 3 | 256 | 0.7692307692307693 | 0.03759398496240601 | 0.07168458781362007 | — |

### Baseline per-class (test) — brief

| Class | P | R | F1 | Acc preds |
|---|---:|---:|---:|---:|
| integrated_circuit | 0.5384615384615384 | 0.2079207920792079 | 0.3 | 156 |
| resistor | 0.49230769230769234 | 0.0427807486631016 | 0.07872078720787208 | 65 |
| capacitor | 0.3684210526315789 | 0.009562841530054645 | 0.018641810918774968 | 19 |
| inductor | None | 0.0 | None | 0 |
| connector | 0.2 | 0.005050505050505051 | 0.009852216748768475 | 5 |
| diode | 1.0 | 0.014925373134328358 | 0.029411764705882353 | 1 |
| transistor | 0.4 | 0.02631578947368421 | 0.04938271604938271 | 5 |
| other | 0.5384615384615384 | 0.05263157894736842 | 0.09589041095890409 | 26 |

## Board-level generalization (test, precision_v1)

Metrics aggregated by `board_id` (images of the same board are not independent).

### Style summary

| Style | Boards | GT boxes | Mean F1 | Mean usable cov% |
|---|---:|---:|---:|---:|
| class_named_crop | 12 | 12 | None | 0.0 |
| named_devboard | 2 | 531 | 0.027010605391073795 | 1.379078612485344 |
| other | 7 | 850 | 0.07224928993517386 | 3.3768611963200565 |
| pcb_vision | 8 | 242 | 0.27205476060155864 | 17.772869022869024 |
| pcba | 62 | 907 | 0.25768774502563296 | 5.366644211503679 |

### Stronger boards (F1≥0.25, GT≥5)

- `kaggle-pcb-vision-44` F1=0.888888888888889 GT=10
- `kaggle-PCBA_1` F1=0.5 GT=11
- `kaggle-pcb-vision-51` F1=0.5 GT=12
- `kaggle-PCBA_103` F1=0.2666666666666667 GT=13

### Weak boards (recall<0.02, GT≥10)

- `kaggle-PCBA_109` recall=0.018867924528301886 GT=53
- `kaggle-s22_front` recall=0.01818181818181818 GT=220
- `kaggle-s12_front` recall=0.01639344262295082 GT=244
- `kaggle-pcb-vision-6` recall=0.009009009009009009 GT=111
- `kaggle-Virtex6` recall=0.006920415224913495 GT=289
- `kaggle-s10_front` recall=0.006493506493506494 GT=154
- `kaggle-PCBA_101` recall=0.0 GT=34
- `kaggle-PCBA_117` recall=0.0 GT=11
- `kaggle-PCBA_160` recall=0.0 GT=12
- `kaggle-PCBA_163` recall=0.0 GT=10
- `kaggle-PCBA_164` recall=0.0 GT=40
- `kaggle-PCBA_18` recall=0.0 GT=12
- `kaggle-PCBA_184` recall=0.0 GT=46
- `kaggle-PCBA_225` recall=0.0 GT=24
- `kaggle-PCBA_257` recall=0.0 GT=19

Full board table: `qa-reports/phase8g/board-level-metrics.json`.

## Detection coverage

usable = GT matched by accepted profile prediction (same class, IoU≥0.5); uncertain = matched only by review-band prediction; missed = no match. Coverage ≠ precision.

- Usable: **3.23%** (82/2542)
- Uncertain-only: **3.34%**
- Missed: **93.43%**

Per-class / per-board coverage: `detection-coverage.json`.

## Review workflow findings

- **accepted_predictions_unverified** — `pass`: VisionAnalysisService sets identification_status=DETECTED (accepted) or REQUIRES_REVIEW (uncertain). Visual class alone never sets IDENTIFIED.
- **uncertain_requires_review** — `pass`: display_tier=review → identification_status=REQUIRES_REVIEW; frontend labels as uncertain.
- **reject_cannot_silently_enter_bom** — `pass`: transfer_to_phase3(only_confirmed=True) skips lines unless identification_status==IDENTIFIED and component_id set. Reject → UNIDENTIFIED.
- **human_confirmation_recorded** — `pass`: review action=confirm writes VisionReview, sets match_source=human_reviewed, identification_status=IDENTIFIED.
- **traceable_diagnostics** — `pass`: Detections keep confidence, bounding_box.display_tier/threshold_applied, crop_path; analysis image_meta.inference_provenance; VisionReview snapshots on actions.
- **verified_materials_gate** — `pass`: MaterialEstimationService._lines_from_visual skips lines unless identification_status==IDENTIFIED and component_id present.
- **automatic_ocr_identify_caveat** — `caveat`: associate_detection may set IDENTIFIED automatically when exact unique part match AND OCR conf≥0.75 with match_source='automatic' — not human_reviewed. Still not from visual class alone; materials path accepts IDENTIFIED. Operators should treat automatic ≠ human confirmation for high-stakes claims.

## Generalization safeguards

- **board_leakage**: `confirmed_pass` — Same physical board must not appear in more than one split.
- **exact_duplicate_groups**: `confirmed_pass` — 
- **near_duplicate_groups**: `confirmed_pass` — Cheap size+prefix heuristic — not perceptual hash.
- **class_imbalance**: `confirmed_issue` — R+C dominate; inductor/diode scarce — confirmed from label counts.
- **dataset_specific_visual_patterns**: `suspected_risk` — Consolidated multi-source corpus (PCBA crops, pcb-vision, tiled boards, class-named crops). Style-dependent F1 differences are descriptive, not proof of causal style bias without controlled experiment.
- **annotation_inconsistency**: `suspected_risk` — Mixed upstream annotators; quality gates check integrity/leakage, not box tightness or IAA.
- **filename_board_inference**: `suspected_risk` — board_id inferred from filenames; visually similar boards with different stems could still leak.

## Remaining limitations

1. Absolute recall/coverage remain too low for unattended PCB BOM extraction.
2. precision_v1 improves precision partly by suppressing detections (coverage drops).
3. Tiny R/C instances + CPU imgsz 416 remain unresolved (Phase 8E).
4. Multi-source style shift; no external camera/lighting set evaluated.
5. Automatic OCR IDENTIFIED path is not human confirmation.

## Recommended next steps (evidence-ranked)

| Rank | Action | Why | Expected impact |
|---:|---|---|---|
| 1 | Keep precision_v1 + mandatory human review; do not treat DETECTED as identity | Workflow already gates BOM/materials on IDENTIFIED | Reliability of *claims*, not detector mAP |
| 2 | Raise effective resolution / tiling for tiny R/C (needs future train or TTA) | Coverage missed% dominates; R/C FN from 8E | Largest coverage lift if compute allows |
| 3 | External board set (new cameras) before any accuracy marketing | Internal test ≠ generalization | Honest reliability bound |
| 4 | Tighten automatic IDENTIFIED → always REQUIRES_REVIEW unless human_reviewed | Caveat in matching.py | Safer material calculations |
| 5 | Minority-class strategy (inductor/diode) only after coverage improves | Zero/near-zero accepted on some classes | Avoid sparse-precision illusions |

**Do not start another training phase without explicit approval.**

## Artifacts

- `class-reliability.json`
- `board-level-metrics.json`
- `detection-coverage.json`
- `workflow-audit.json`
- `safeguards.json`
- Repro: `scripts/phase8g_reliability_audit.py`
