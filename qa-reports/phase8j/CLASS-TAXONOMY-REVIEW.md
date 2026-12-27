# Phase 8J — Class taxonomy review

**Generated:** 2026-12-19T12:57:55.809347+00:00

Current counts: `{"resistor": 10030, "capacitor": 10620, "integrated_circuit": 3300, "diode": 746, "other": 2543, "connector": 1309, "inductor": 325, "transistor": 756}`

`other` collapsed from: battery, button, buzzer, clock, display, fuse, heatsink, led, pads, pins, potentiometer, relay, switch, transducer, transformer

## Findings

- **other_too_heterogeneous** (high): 15 upstream types collapsed into `other` (2543 boxes).
- **rare_clean_examples** (high): inductor=325, diode=746, transistor=756 — too few for reliable single-stage learning.
- **resistor_capacitor_dominance** (medium): R+C share 69.7% — imbalance + visual similarity.

## Proposed taxonomy (labels NOT modified)

```json
{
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
}
```

Existing YOLO label files were not modified in Phase 8J.

