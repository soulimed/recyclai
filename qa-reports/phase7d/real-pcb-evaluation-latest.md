# Real PCB Evaluation — Phase 7D

**Generated:** 2026-12-18T19:56:21.358652+00:00
**Overall:** `blocked`
- images=0 labels=0 weights_ok=False

## Missing prerequisites
- No labelled PCB images under data/vision/{train,val,test}/images
- No YOLO label .txt files under data/vision/*/labels
- VISION_YOLO_WEIGHTS not set to an existing local .pt file (no silent download)

## Procedure

- 1. Obtain licensed PCB photographs and YOLO labels (class ids matching dataset.yaml).
- 2. Place into data/vision/train|val|test/{images,labels}; keep same board in one split only.
- 3. Optionally add boards.json mapping stem→board_id.
- 4. Train or obtain a PCB-specific .pt locally; set VISION_YOLO_WEIGHTS to that path.
- 5. python backend/scripts/vision_dataset_validate.py --root ../data/vision
- 6. python backend/scripts/run_vision_evaluation.py  # extend to load real preds when weights exist
- 7. Never commit private corpora or secrets without approval.

Real PCB precision/recall/mAP were NOT computed because prerequisites are missing. Synthetic fixture metrics from Phase 7C remain available under qa-reports/vision/.
