# Phase 8D — PCB Detection Performance Improvement

## Objective

Improve actual PCB component detection vs the Phase 8C smoke-test baseline, without fabricating annotations or silently downloading hub weights.

## What was done

1. **Audit** — documented why 8C failed (`qa-reports/phase8d/AUDIT-BASELINE.md`): from-scratch init, 3 epochs, 25% data, imgsz 256, CPU, unstable cls loss.
2. **Dataset** — confirmed 8-class remap usefulness, imbalance (R/C dominate; inductor scarce); no annotation fabrication.
3. **Hardware** — CPU-only i7-1370P, ~16 GB RAM, Intel UHD → realistic config imgsz 416 / batch 2 / full data / 30 epochs.
4. **Train** — warm-start from local `pcb_baseline_8c_best.pt` → `pcb_improved_8d` (`scripts/phase8d_improved_train.py`).
5. **Eval + promote** — held-out comparison; promote only if test mAP50 improves (`scripts/phase8d_compare_and_promote.py`).
6. **Integration** — `active.pt` points at improved checkpoint; demo fallback unchanged when weights missing; identity/material rules unchanged.

## Results (held-out test, Ultralytics)

| | 8C baseline | 8D improved |
|---|---:|---:|
| mAP@50 | 0.0005 | **0.0658** |
| mAP@50:95 | 0.0001 | **0.0327** |
| Recall | 0.01 | **0.095** |

Promoted. Baseline retained at `data/vision/weights/pcb_baseline_8c_best.pt`.

## Remaining gaps

- Absolute performance still weak (especially resistor/capacitor/inductor).
- GPU + higher imgsz / longer schedule would be the next practical step if hardware allows.
- Upstream license clearance still open.
