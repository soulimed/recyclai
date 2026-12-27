# Vision Evaluation — Phase 7C

## Stages (kept separate)

1. Detection (boxes + class)  
2. OCR (marking text)  
3. Component identification / matching  
4. Material verification (never inferred from images)

## Dataset tooling

Existing: `app/modules/vision/dataset` + `scripts/vision_dataset_validate.py`

Phase 7C adds:

- Board-aware leakage check (`boards.json` / `validate_board_splits`)  
- Near-duplicate heuristic (size + head hash)  
- Statistics flag `accuracy_claim_allowed` only when paired labels exist  

## Metrics

Implemented in `app/modules/vision/evaluation/metrics.py`:

- Precision / recall / F1  
- mAP@50 (VOC 11-point AP)  
- mAP@50:95 (mean over IoU 0.50–0.95)  
- OCR CER / WER / exact match  
- Matching top-1 accuracy  
- Confidence calibration bins + false-positive count  

## Reports

```bash
cd backend
python scripts/run_vision_evaluation.py
```

→ `qa-reports/vision/vision-eval-latest.{json,md}`

## Limitations

- Default CI uses **labelled synthetic** boxes — not real PCB photos.  
- Without `VISION_YOLO_WEIGHTS`, real inference accuracy is **not** evaluated.  
- Empty dataset tree → metrics null with explicit “not claimed” notes.  
- Demo mode remains separate from real model inference.  
