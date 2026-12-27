# Phase 8F — Generalization and bias notes

Evidence is limited to the consolidated Kaggle corpus (val/test splits).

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

## What we do **not** claim

- Real-world camera / lighting generalization
- Production precision/recall guarantees
- That board-id repair eliminates all leakage (filename inference residual risk)
