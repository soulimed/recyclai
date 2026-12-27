# Phase 8C Baseline Evaluation (held-out test)

**Generated:** 2026-12-19T11:16:22.349634+00:00
**Weights:** `C:\Users\MohamedSouli\OneDrive - Regnology Germany GmbH\Desktop\PDS project\data\vision\weights\pcb_improved_8d_best.pt`
**Test images:** 91

## Ultralytics test split (when available)

```json
{
  "map50": 0.06578625359801796,
  "map50_95": 0.032733144378478976,
  "precision": 0.1673638383132729,
  "recall": 0.09472223768389106
}
```

## Box metrics @ IoU 0.5 (internal)

```json
{
  "precision": 0.43596059113300495,
  "recall": 0.06963021243115657,
  "f1": 0.12008141112618724,
  "mAP50": 0.09463997899326755,
  "mAP50_95": 0.048178841769474456,
  "per_class": {
    "other": {
      "tp": 32,
      "fp": 71,
      "fn": 234
    },
    "integrated_circuit": {
      "tp": 98,
      "fp": 101,
      "fn": 306
    },
    "resistor": {
      "tp": 35,
      "fp": 35,
      "fn": 713
    },
    "connector": {
      "tp": 1,
      "fp": 6,
      "fn": 197
    },
    "capacitor": {
      "tp": 7,
      "fp": 12,
      "fn": 725
    },
    "transistor": {
      "tp": 3,
      "fp": 3,
      "fn": 73
    },
    "diode": {
      "tp": 1,
      "fp": 1,
      "fn": 66
    },
    "inductor": {
      "tp": 0,
      "fp": 0,
      "fn": 51
    }
  },
  "confusion_matrix": {
    "other": {
      "other": 32,
      "__background__": 71
    },
    "integrated_circuit": {
      "integrated_circuit": 98,
      "__background__": 101
    },
    "resistor": {
      "resistor": 35,
      "__background__": 35
    },
    "connector": {
      "__background__": 6,
      "connector": 1
    },
    "capacitor": {
      "capacitor": 7,
      "__background__": 12
    },
    "transistor": {
      "__background__": 3,
      "transistor": 3
    },
    "diode": {
      "diode": 1,
      "__background__": 1
    }
  },
  "tp": 177,
  "fp": 229,
  "fn": 2365,
  "sample_size": 2542,
  "iou_threshold": 0.5,
  "model_version": null,
  "dataset_version": null,
  "evaluation_date": "2026-12-19T11:16:10.611792+00:00",
  "note": "Metrics computed on supplied labelled samples only \u2014 not a production accuracy claim.",
  "fixture_kind": "labelled"
}
```

## Limitations

- Baseline model; metrics are not general PCB detection accuracy
- Test set must not be used for training/tuning
- Low imgsz / limited epochs / CPU — expect weak absolute numbers