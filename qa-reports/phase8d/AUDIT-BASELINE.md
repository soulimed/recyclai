# Phase 8D — Baseline audit

## Why Phase 8C smoke-test failed as a detector

| Factor | Observation | Impact |
|---|---|---|
| Initialization | `yolov8n.yaml` from scratch (`pretrained=False`) | No ImageNet/COCO features; needs many epochs |
| Schedule | 3 epochs, `fraction=0.25` | ~178 train images/epoch — underfitting |
| Resolution | imgsz **256** | Tiny components (R/C) poorly resolved |
| Hardware | CPU only, ~1–2.5 GB free RAM | Forced tiny batch; no CUDA |
| Val curves | `val/cls_loss` exploded (5.7 → **470**) | Unstable early training; near-random boxes |
| Held-out | mAP50 ≈ 0.0005, recall ≈ 0.01 | Smoke test only |

## Class distribution (all splits, remapped)

| Class | Boxes | Share |
|---|---|---|
| capacitor | 10,620 | 35.8% |
| resistor | 10,030 | 33.9% |
| integrated_circuit | 3,300 | 11.1% |
| other | 2,543 | 8.6% |
| connector | 1,309 | 4.4% |
| transistor | 756 | 2.6% |
| diode | 746 | 2.5% |
| inductor | 325 | 1.1% |

**Imbalance:** R/C dominate; inductor is scarce. Collapsing LED/battery/switch/… into `other` adds label noise but was intentional for RECYCLAI ontology — **not** changed by fabricating remaps.

## Mapping assessment

- Core 7 (+`other`) remain useful for Visual BOM.
- Important fine types (LED, fuse, …) are lost into `other` — hurts purity of `other`, not a reason to invent boxes.
- Do **not** drop minority classes; monitor per-class mAP instead.

## Annotation / image notes

- Mixed upstream sources → inconsistent resolution and style.
- Board-aware splits already repaired in 8C (no train/test board leakage).

## Experiment policy for 8D

1. Keep `pcb_baseline_8c_best.pt` frozen for comparison.
2. No silent hub `.pt` download.
3. Prefer warm-start from **local** 8C checkpoint + full train set + higher imgsz + more epochs.
4. Promote `active.pt` only if held-out test mAP50 improves vs baseline.
