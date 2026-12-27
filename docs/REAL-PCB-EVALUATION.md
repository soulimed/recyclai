# Real PCB Evaluation — Phase 7D

**Generated:** 2026-12-18  
**Overall:** `blocked`

## Prerequisites inspected

| Prerequisite | Status |
|---|---|
| Labelled images under `data/vision/{train,val,test}/images` | **0 images** |
| YOLO `.txt` labels under `data/vision/*/labels` | **0 labels** |
| Local `VISION_YOLO_WEIGHTS` pointing at an existing `.pt` | **missing** (no silent download) |
| `data/vision/dataset.yaml` | present (class schema only) |

## Metrics

Precision, recall, F1, mAP@50, mAP@50:95, OCR accuracy, and component-matching scores for **genuine labelled PCBs** were **not computed**.

No weights, labels, detections, or accuracy figures were invented.

Synthetic fixture metrics from Phase 7C remain under `qa-reports/vision/` and must not be cited as field PCB accuracy.

## Reproducible preparation procedure

1. Obtain **licensed** PCB photographs and YOLO labels (class ids matching `dataset.yaml`).
2. Place into `data/vision/train|val|test/{images,labels}`; keep the same board in one split only.
3. Optionally add `boards.json` mapping stem → board_id for leakage checks.
4. Train or obtain a PCB-specific `.pt` **locally**; set `VISION_YOLO_WEIGHTS` to that path.
5. `python backend/scripts/vision_dataset_validate.py --root ../data/vision`
6. `python backend/scripts/run_vision_evaluation.py` (extend to load real preds when weights exist)
7. `python scripts/phase7d_real_pcb_evaluation.py`
8. Never commit private corpora or secrets without approval.

## False positive / false negative analysis

Deferred until labelled predictions exist. When available, report per-class confusion and OCR vs matching separately.

Machine-readable: `qa-reports/phase7d/real-pcb-evaluation-latest.json`
