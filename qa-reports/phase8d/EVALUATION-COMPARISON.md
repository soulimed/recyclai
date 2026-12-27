# Phase 8D — Evaluation comparison (held-out test)

**Source metrics:** Ultralytics `model.val(split=test)` + labelled box metrics in `comparison-latest.json`.

## Headline (Ultralytics test split)

| Metric | Phase 8C baseline | Phase 8D candidate | Δ |
|---|---:|---:|---:|
| mAP@50 | 0.000468 | **0.065786** | +0.0653 |
| mAP@50:95 | 0.000122 | **0.032733** | +0.0326 |
| Precision | 0.2515 | 0.1674 | −0.084 |
| Recall | 0.0098 | **0.0947** | +0.085 |
| F1 (from P/R) | ≈0.019 | ≈0.120 | +0.101 |

**Decision:** Promote — candidate test mAP50 **0.065786 > 0.000468**.  
`active.pt` ← `pcb_improved_8d_best.pt`. Baseline kept for comparison.

## Labelled box metrics (IoU 0.5, same test GT)

| Metric | 8C | 8D |
|---|---:|---:|
| Precision | 0.292 | **0.436** |
| Recall | 0.0028 | **0.0696** |
| F1 | 0.0055 | **0.120** |
| mAP50 (box helper) | 0.034 | **0.095** |
| TP / FP / FN | 7 / 17 / 2535 | **177 / 229 / 2365** |

## Per-class (8D candidate, TP/FP/FN)

| Class | TP | FP | FN |
|---|---:|---:|---:|
| integrated_circuit | 98 | 101 | 306 |
| resistor | 35 | 35 | 713 |
| other | 32 | 71 | 234 |
| capacitor | 7 | 12 | 725 |
| transistor | 3 | 3 | 73 |
| connector | 1 | 6 | 197 |
| diode | 1 | 1 | 66 |
| inductor | 0 | 0 | 51 |

**Honesty:** Improvement is real vs the smoke baseline, but absolute performance remains weak (especially R/C/inductor). Not a production accuracy claim. Visual class ≠ part identity; composition never from image alone.

## Artifacts

- `qa-reports/phase8d/comparison-latest.json`
- `qa-reports/phase8d/eval-baseline8c.json`
- `qa-reports/phase8d/eval-improved8d.json`
