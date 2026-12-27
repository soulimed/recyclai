# Phase 8J — Evaluation correction

**Generated:** 2026-12-19T12:57:55.809347+00:00

**Bug:** evaluate_detections matched across images when image_id absent from matching logic; apply_profile NMS across multi-image batches

**Fix:** image_id enforced when present; apply_profile_per_image for batch scoring

## Definitions

```json
{
  "precision": "TP / (TP + FP); TP = same-image same-class IoU\u2265thr match (greedy by confidence).",
  "recall": "TP / (TP + FN); FN = unmatched GT boxes.",
  "usable_coverage": "When using accepted-tier preds only, usable_coverage = TP / |GT| = recall (same denominators)."
}
```

## Validation (corrected)

- image_id_enforced: True
- P/R/F1: 0.5255972696245734 / 0.04631578947368421 / 0.08512990602542843
- usable%: 4.631578947368421
- TP/FP/FN: 154 / 139 / 3171

## Legacy comparison (IDs stripped)

- P/R: 0.6460176991150443 / 0.043909774436090225

## Historical Phase 8H test (as published)

```json
{
  "precision": 0.6180257510729614,
  "recall": 0.05664830841856806,
  "usable_pct": 5.2321007081038555,
  "label": "as published in Phase 8H \u2014 may include cross-image TP inflation"
}
```

## Retrospective test (if cache available)

```json
{
  "source": "phase8g/cache/test_raw_preds.json + corrected evaluator",
  "note": "RETROSPECTIVE \u2014 not used for tuning; cache may be imgsz/conf of 8G era",
  "corrected": {
    "metrics": {
      "precision": 0.5625,
      "recall": 0.042486231313926044,
      "f1": 0.07900512070226774,
      "mAP50": 0.04682765151515152,
      "mAP50_95": 0.026687303523233313,
      "per_class": {
        "other": {
          "tp": 19,
          "fp": 30,
          "fn": 247
        },
        "integrated_circuit": {
          "tp": 74,
          "fp": 36,
          "fn": 330
        },
        "resistor": {
          "tp": 12,
          "fp": 11,
          "fn": 736
        },
        "connector": {
          "tp": 0,
          "fp": 4,
          "fn": 198
        },
        "capacitor": {
          "tp": 3,
          "fp": 3,
          "fn": 729
        },
        "transistor": {
          "tp": 0,
          "fp": 0,
          "fn": 76
        },
        "inductor": {
          "tp": 0,
          "fp": 0,
          "fn": 51
        },
        "diode": {
          "tp": 0,
          "fp": 0,
          "fn": 67
        }
      },
      "confusion_matrix": {
        "other": {
          "__background__": 30,
          "other": 19
        },
        "integrated_circuit": {
          "integrated_circuit": 74,
          "__background__": 36
        },
        "resistor": {
          "__background__": 11,
          "resistor": 12
        },
        "connector": {
          "__background__": 4
        },
        "capacitor": {
          "capacitor": 3,
          "__background__": 3
        }
      },
      "tp": 108,
      "fp": 84,
      "fn": 2434,
      "sample_size": 2542,
      "iou_threshold": 0.5,
      "image_id_enforced": true,
      "model_version": null,
      "dataset_version": null,
      "evaluation_date": "2026-12-19T13:05:23.510404+00:00",
      "note": "Metrics computed on supplied labelled samples only \u2014 not a production accuracy claim. When image_id is present on preds/GT, matches require the same image (Phase 8J).",
      "fixture_kind": "labelled",
      "definitions": {
        "precision": "TP / (TP + FP); TP = same-image same-class IoU\u2265thr match (greedy by confidence).",
        "recall": "TP / (TP + FN); FN = unmatched GT boxes.",
        "usable_coverage": "When using accepted-tier preds only, usable_coverage = TP / |GT| = recall (same denominators)."
      }
    },
    "accepted": 192,
    "review": 385,
    "usable_pct": 4.248623131392605,
    "recall": 0.042486231313926044,
    "precision": 0.5625,
    "f1": 0.07900512070226774,
    "image_id_enforced": true
  },
  "historical_8h_reported": {
    "precision": 0.6180257510729614,
    "recall": 0.05664830841856806,
    "usable_pct": 5.2321007081038555
  }
}
```

Test metrics were **not** used to select thresholds or models.

