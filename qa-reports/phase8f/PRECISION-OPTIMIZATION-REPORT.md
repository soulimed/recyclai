# Phase 8F — Precision optimization (no training)

**Generated:** 2026-12-19T12:12:27.009729+00:00
**Weights:** `pcb_improved_8d_best.pt` (unchanged; 8C/8D/active preserved)
**Profile:** `precision_v1` — tuned on **validation** only

## Selected operating point

- Global confidence: **0.4**
- Class-specific: `{}`
- NMS IoU: **0.4**, duplicate IoU: **0.8**
- Review band floor: **0.15** (uncertain dets preserved)
- Criterion: max precision s.t. recall>=0.0274 (50% of baseline@0.25 recall=0.0547); tie-break F1

## Validation comparison (tuning set)

| Profile | Precision | Recall | F1 | TP | FP | FN |
|---|---:|---:|---:|---:|---:|---:|
| baseline_v1 (0.25) | 0.5777777777777777 | 0.05473684210526316 | 0.09999999999999999 | 182 | 133 | 3143 |
| **precision_v1** | **0.689873417721519** | 0.032781954887218044 | 0.06258972150445019 | 109 | 49 | 3216 |

Review-band detections retained (not in precision metrics): **372**

## Held-out test (single evaluation after selection)

| Profile | Precision | Recall | F1 | TP | FP | FN | mAP50 |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline_v1 | 0.5090252707581228 | 0.05546813532651455 | 0.10003547357218873 | 141 | 136 | 2401 | 0.08665126074174581 |
| **precision_v1** | **0.6571428571428571** | 0.03619197482297404 | 0.0686055182699478 | 92 | 48 | 2450 | 0.061049323017408126 |

## False-positive patterns (validation, precision_v1)

- FP count: 55 (wrong-class 24)
- By class: `{"integrated_circuit": 28, "other": 13, "resistor": 11, "connector": 3}`
- By size: `{"large_>=0.05": 18, "small_0.001-0.01": 32, "medium_0.01-0.05": 4, "tiny_<0.001": 1}`
- By image style: `{"pcba": 44, "other_board": 7, "pcb_vision": 4}`

### FP figures

- `qa-reports/phase8f/figures/fp_val_00_PCBA_541.jpg`
- `qa-reports/phase8f/figures/fp_val_01_PCBA_97.jpg`
- `qa-reports/phase8f/figures/fp_val_02_s4_back.jpg`
- `qa-reports/phase8f/figures/fp_val_03_PCBA_113.jpg`
- `qa-reports/phase8f/figures/fp_val_04_PCBA_521.jpg`
- `qa-reports/phase8f/figures/fp_val_05_pcb-vision-48.jpg`
- `qa-reports/phase8f/figures/fp_val_06_PCBA_27.jpg`
- `qa-reports/phase8f/figures/fp_val_07_PCBA_145.jpg`

## Generalization / bias (descriptive)

```json
{
  "by_board_style": {
    "class_named_crop": {
      "gt_boxes": 2,
      "pred_boxes": 0,
      "precision": null,
      "recall": 0.0,
      "f1": null,
      "images": 2
    },
    "other_board": {
      "gt_boxes": 1934,
      "pred_boxes": 20,
      "precision": 0.65,
      "recall": 0.00672182006204757,
      "f1": 0.01330603889457523,
      "images": 13
    },
    "pcb_vision": {
      "gt_boxes": 379,
      "pred_boxes": 11,
      "precision": 0.6363636363636364,
      "recall": 0.018469656992084433,
      "f1": 0.035897435897435895,
      "images": 8
    },
    "pcba": {
      "gt_boxes": 1010,
      "pred_boxes": 127,
      "precision": 0.6929133858267716,
      "recall": 0.08712871287128712,
      "f1": 0.1547933157431838,
      "images": 69
    }
  },
  "imbalance_note": "Class-named crops and PCBA boards differ in framing/resolution; metrics here describe internal validation slices only \u2014 not external generalization.",
  "board_leakage": "Phase 8C repaired board-id leakage (quality gates PASS). Filename-inferred board ids remain a residual risk.",
  "minority_classes": [
    "inductor",
    "diode",
    "connector",
    "transistor"
  ]
}
```

## Integration

- Profile file: `data/vision/inference_profiles/precision_v1.json`
- Env: `VISION_INFERENCE_PROFILE=precision_v1` (default)
- Uncertain band → `identification_status=REQUIRES_REVIEW`
- Accepted band → `DETECTED` (still **not** confirmed identity)

## Honesty

- No retraining; no checkpoint replacement.
- Thresholds were **not** tuned on the test set.
- Precision gains may reduce recall — by design for this phase.
- Do not claim external generalization from these slices.
