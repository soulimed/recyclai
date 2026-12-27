# Phase 8F — Precision optimization and generalization

## Objective

Improve **precision** of PCB component *detection* without retraining or replacing checkpoints. Tune operating points on **validation** only; evaluate the selected profile once on held-out **test**.

## What did not change

- `pcb_baseline_8c_best.pt`
- `pcb_improved_8d_best.pt`
- `active.pt`
- Phase 8C / 8D reports

## What changed

| Piece | Role |
|---|---|
| `app/modules/vision/inference_profile.py` | Profiles: global/class conf, NMS, duplicate suppression, review band |
| `data/vision/inference_profiles/baseline_v1.json` | Legacy conf=0.25 |
| `data/vision/inference_profiles/precision_v1.json` | Val-selected (conf=0.40, nms=0.40, dup=0.80) |
| `VISION_INFERENCE_PROFILE` | Default `precision_v1` |
| DetectionService | Low model floor → profile post-filter → accepted + uncertain |
| Persistence | `DETECTED` vs `REQUIRES_REVIEW`; provenance in `image_meta` |
| Frontend | Shows confidences; color by status; profile banner |

## Results (evidence)

**Validation (tuning):** precision **0.58 → 0.69**; recall 0.055 → 0.033; 372 uncertain boxes kept for review.

**Held-out test (once):** precision **0.51 → 0.66**; recall 0.055 → 0.036.

FP on val (precision profile): dominated by `integrated_circuit` / `other`, often on PCBA-style images; mix of small and large false boxes.

## Honesty

- Precision↑ trades recall↓ by design for this phase.
- Not a generalization claim beyond this corpus.
- Visual class ≠ confirmed identity; materials never from image alone.

## Re-run

```powershell
$env:YOLO_OFFLINE='1'
.\backend\.venv\Scripts\python.exe scripts\phase8f_precision_optimize.py
```
