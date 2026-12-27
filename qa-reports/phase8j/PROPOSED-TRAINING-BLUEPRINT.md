# Phase 8J — Proposed training blueprint (not executed)

**Generated:** 2026-12-19T12:57:55.809347+00:00

```json
{
  "status": "blueprint_only_not_executed",
  "pretrained_options": [
    {
      "option": "Ultralytics YOLOv8n/s COCO .pt",
      "license": "AGPL-3.0 (Ultralytics) \u2014 requires commercial license OR avoid AGPL distribution",
      "action": "Do not download until legal approves AGPL or commercial terms"
    },
    {
      "option": "Train from yaml scratch again",
      "license": "N/A",
      "action": "Not recommended \u2014 Phase 8C proved this fails for this task"
    },
    {
      "option": "Operator-supplied local pretrained weights with clear license",
      "license": "Must be documented in PROVENANCE",
      "action": "Preferred path when available"
    }
  ],
  "architecture_resolution": {
    "imgsz": "\u2265640; evaluate 960 if GPU available",
    "small_object": "mosaic + multi-scale; optional tiled infer after checkpoint quality improves",
    "model_size": "yolov8s preferred over n if compute allows"
  },
  "dataset_plan": {
    "include_families": [
      "pcba"
    ],
    "review_before_include": [
      "oriented_class_crop",
      "other",
      "pcb_vision"
    ],
    "exclude_until_cleared": [
      "fics_named_board",
      "fics_tiled",
      "kuo_s_series"
    ],
    "balancing": "class weights / copy-paste for rare classes; downsample extreme R/C density carefully",
    "splits": "board-aware; source-aware reporting; never leak board_id across splits",
    "annotation_gates": [
      "reject images with large area and \u22645 boxes unless documented crop",
      "flag IC-only boards with visible discretes for human review",
      "keep original dataset immutable; training views via allow-lists"
    ]
  },
  "taxonomy_plan": {
    "status": "proposal_only_labels_unchanged",
    "detection_head": [
      "integrated_circuit",
      "passive_smd",
      "connector",
      "semiconductor_discrete",
      "other_known"
    ],
    "optional_second_stage": {
      "passive_smd": [
        "resistor",
        "capacitor",
        "inductor"
      ],
      "semiconductor_discrete": [
        "diode",
        "transistor"
      ]
    },
    "exclude_from_primary_kpi": [
      "other"
    ],
    "rationale": "Hierarchical detect-then-classify reduces pressure on tiny visually similar classes while preserving RECYCLAI identity needs at the review/OCR stage."
  },
  "preprocessing": {
    "shared_spec": "data/vision/preprocessing_spec_v1.json",
    "val_selection": "tie_prefer_raw_for_consistency",
    "align_production_after_approval": true
  },
  "training_controls": {
    "early_stopping": "patience on val mAP50 / usable coverage",
    "overfitting": "board-level val; monitor train-val gap",
    "epochs": "enough to plateau (>>30 if from weak init; with pretrained fewer may suffice)",
    "no_test_tuning": true
  },
  "external_evaluation": {
    "required": true,
    "note": "Hold out a never-seen physical board set before claiming generalization"
  },
  "small_object_inference": {
    "practical_now": "full-frame imgsz=640 (already in precision_v1) as default inference",
    "for_next_training": "multi-scale / mosaic + optional SAHI-style tiles at train or infer time; prefer tile\u2265640 with overlap 0.2\u20130.3 after a stronger checkpoint exists",
    "not_promoted": "tiled inference remains exploratory until full-val corrected eval + stronger model",
    "960_1280_fullframe": "reduces tiny-object fraction but CPU cost rises; defer until GPU or approved longer runs"
  },
  "do_not_start_until": [
    "Operator approves source allow-list / license clearances",
    "Pretrained weight license approved",
    "Shared preprocess adopted in train+serve",
    "Explicit Phase 9 / training kickoff"
  ]
}
```

**Do not download weights or start training until explicit approval.**

