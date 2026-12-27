# Vision Model Evaluation — Phase 8B

## Availability (this workstation)

| Prerequisite | Status |
|---|---|
| Labelled test images | **Missing** (0) |
| Local YOLO `.pt` via `VISION_YOLO_WEIGHTS` | **Missing** |
| Ultralytics (optional, for live inference) | May be absent |

**Overall:** real-world metrics **blocked**. No accuracy figures invented.

## Model format

- Ultralytics YOLO `.pt` with class ids matching `data/vision/dataset.yaml`
- Set `VISION_YOLO_WEIGHTS` to an **existing local** file
- Train explicitly: `python backend/scripts/vision_train.py --data ../data/vision/dataset.yaml --model <local_or_arch>`
- **No silent downloads** of PCB weights from the API or evaluation scripts

## Run evaluation

```bash
python scripts/phase8b_vision_evaluation.py
```

When prerequisites are met, the script reports precision, recall, F1, mAP@50, mAP@50:95, FP/FN counts, and confidence calibration on the **test** split only.

## Baselines

- Synthetic fixture metrics: `qa-reports/vision/` (Phase 7C) — **not** field PCB accuracy
- Real test metrics: `qa-reports/phase8b/vision-evaluation-latest.*` when unblocked

## OCR / matching

OCR and catalog matching remain separate from detection mAP. Visual BOM lines stay unconfirmed until review. PCB images are **not** material-composition evidence.
