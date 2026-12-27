# Phase 8J — Small-object strategy

**Generated:** 2026-12-19T12:57:55.809347+00:00

## Object size after letterbox (validation)

```json
{
  "416": {
    "median_min_side_px": 5.851023622047244,
    "p10_min_side_px": 2.2674418604651163,
    "pct_lt_8px": 60.330827067669176,
    "pct_lt_16px": 79.6390977443609
  },
  "640": {
    "median_min_side_px": 9.001574803149605,
    "p10_min_side_px": 3.488372093023256,
    "pct_lt_8px": 44.330827067669176,
    "pct_lt_16px": 67.24812030075188
  },
  "960": {
    "median_min_side_px": 13.502362204724408,
    "p10_min_side_px": 5.232558139534883,
    "pct_lt_8px": 30.67669172932331,
    "pct_lt_16px": 54.91729323308271
  },
  "1280": {
    "median_min_side_px": 18.00314960629921,
    "p10_min_side_px": 6.976744186046512,
    "pct_lt_8px": 15.488721804511279,
    "pct_lt_16px": 44.330827067669176
  }
}
```

## Tile cost model

```json
[
  {
    "tile_px": 640,
    "overlap": 0.2,
    "mean_tiles_on_large_val_sample": 92,
    "max_tiles": 176,
    "approx_relative_cost_vs_fullframe": 92,
    "scope": "exploratory_cost_model"
  },
  {
    "tile_px": 640,
    "overlap": 0.3,
    "mean_tiles_on_large_val_sample": 114.16666666666667,
    "max_tiles": 216,
    "approx_relative_cost_vs_fullframe": 114.16666666666667,
    "scope": "exploratory_cost_model"
  },
  {
    "tile_px": 512,
    "overlap": 0.2,
    "mean_tiles_on_large_val_sample": 147.25,
    "max_tiles": 280,
    "approx_relative_cost_vs_fullframe": 147.25,
    "scope": "exploratory_cost_model"
  },
  {
    "tile_px": 768,
    "overlap": 0.2,
    "mean_tiles_on_large_val_sample": 66.5,
    "max_tiles": 126,
    "approx_relative_cost_vs_fullframe": 66.5,
    "scope": "exploratory_cost_model"
  }
]
```

## Exploratory runtime probe (subset — not for promotion)

```json
{
  "n_images": 8,
  "label": "EXPLORATORY_SUBSET \u2014 not for promotion",
  "full_640": {
    "metrics": {
      "precision": 0.6285714285714286,
      "recall": 0.01870748299319728,
      "f1": 0.03633360858794385,
      "mAP50": 0.043093270365997645,
      "mAP50_95": 0.018401451489686783,
      "per_class": {
        "integrated_circuit": {
          "tp": 22,
          "fp": 11,
          "fn": 41
        },
        "other": {
          "tp": 0,
          "fp": 1,
          "fn": 45
        },
        "capacitor": {
          "tp": 0,
          "fp": 1,
          "fn": 576
        },
        "resistor": {
          "tp": 0,
          "fp": 0,
          "fn": 433
        },
        "inductor": {
          "tp": 0,
          "fp": 0,
          "fn": 20
        },
        "transistor": {
          "tp": 0,
          "fp": 0,
          "fn": 7
        },
        "diode": {
          "tp": 0,
          "fp": 0,
          "fn": 9
        },
        "connector": {
          "tp": 0,
          "fp": 0,
          "fn": 23
        }
      },
      "confusion_matrix": {
        "integrated_circuit": {
          "integrated_circuit": 22,
          "__background__": 11
        },
        "other": {
          "__background__": 1
        },
        "capacitor": {
          "__background__": 1
        }
      },
      "tp": 22,
      "fp": 13,
      "fn": 1154,
      "sample_size": 1176,
      "iou_threshold": 0.5,
      "image_id_enforced": true,
      "model_version": null,
      "dataset_version": null,
      "evaluation_date": "2026-12-19T12:59:56.665780+00:00",
      "note": "Metrics computed on supplied labelled samples only \u2014 not a production accuracy claim. When image_id is present on preds/GT, matches require the same image (Phase 8J).",
      "fixture_kind": "labelled",
      "definitions": {
        "precision": "TP / (TP + FP); TP = same-image same-class IoU\u2265thr match (greedy by confidence).",
        "recall": "TP / (TP + FN); FN = unmatched GT boxes.",
        "usable_coverage": "When using accepted-tier preds only, usable_coverage = TP / |GT| = recall (same denominators)."
      }
    },
    "accepted": 35,
    "review": 74,
    "usable_pct": 1.870748299319728,
    "recall": 0.01870748299319728,
    "precision": 0.6285714285714286,
    "f1": 0.03633360858794385,
    "image_id_enforced": true,
    "seconds": 5.6704335999675095,
    "sec_per_image": 0.7088041999959387
  },
  "tiled_640_ov20": {
    "metrics": {
      "precision": 0.040238450074515646,
      "recall": 0.02295918367346939,
      "f1": 0.029236599891716297,
      "mAP50": 0.01901941954758856,
      "mAP50_95": 0.013360275288092189,
      "per_class": {
        "other": {
          "tp": 2,
          "fp": 608,
          "fn": 43
        },
        "integrated_circuit": {
          "tp": 4,
          "fp": 9,
          "fn": 59
        },
        "capacitor": {
          "tp": 21,
          "fp": 15,
          "fn": 555
        },
        "resistor": {
          "tp": 0,
          "fp": 11,
          "fn": 433
        },
        "diode": {
          "tp": 0,
          "fp": 1,
          "fn": 9
        },
        "inductor": {
          "tp": 0,
          "fp": 0,
          "fn": 20
        },
        "transistor": {
          "tp": 0,
          "fp": 0,
          "fn": 7
        },
        "connector": {
          "tp": 0,
          "fp": 0,
          "fn": 23
        }
      },
      "confusion_matrix": {
        "other": {
          "__background__": 608,
          "other": 2
        },
        "integrated_circuit": {
          "__background__": 9,
          "integrated_circuit": 4
        },
        "capacitor": {
          "capacitor": 21,
          "__background__": 15
        },
        "resistor": {
          "__background__": 11
        },
        "diode": {
          "__background__": 1
        }
      },
      "tp": 27,
      "fp": 644,
      "fn": 1149,
      "sample_size": 1176,
      "iou_threshold": 0.5,
      "image_id_enforced": true,
      "model_version": null,
      "dataset_version": null,
      "evaluation_date": "2026-12-19T13:04:32.637281+00:00",
      "note": "Metrics computed on supplied labelled samples only \u2014 not a production accuracy claim. When image_id is present on preds/GT, matches require the same image (Phase 8J).",
      "fixture_kind": "labelled",
      "definitions": {
        "precision": "TP / (TP + FP); TP = same-image same-class IoU\u2265thr match (greedy by confidence).",
        "recall": "TP / (TP + FN); FN = unmatched GT boxes.",
        "usable_coverage": "When using accepted-tier preds only, usable_coverage = TP / |GT| = recall (same denominators)."
      }
    },
    "accepted": 671,
    "review": 1665,
    "usable_pct": 2.295918367346939,
    "recall": 0.02295918367346939,
    "precision": 0.040238450074515646,
    "f1": 0.029236599891716297,
    "image_id_enforced": true,
    "seconds": 194.7649303000071,
    "sec_per_image": 24.34561628750089
  }
}
```

## Recommendation

```json
{
  "practical_now": "full-frame imgsz=640 (already in precision_v1) as default inference",
  "for_next_training": "multi-scale / mosaic + optional SAHI-style tiles at train or infer time; prefer tile\u2265640 with overlap 0.2\u20130.3 after a stronger checkpoint exists",
  "not_promoted": "tiled inference remains exploratory until full-val corrected eval + stronger model",
  "960_1280_fullframe": "reduces tiny-object fraction but CPU cost rises; defer until GPU or approved longer runs"
}
```

