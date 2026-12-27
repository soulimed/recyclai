# Phase 8B Dataset Preparation

**Generated:** 2026-12-18T20:29:58.018428+00:00
**Overall:** `incomplete`
**Paired samples:** 0
**Data class:** `empty_or_unlabelled`

## Missing

- No paired image/label samples under data/vision/{train,val,test}
- boards.json missing — board-aware leakage checks incomplete
- PROVENANCE.json missing — copy PROVENANCE.template.json and fill licensing

## Procedure

- 1. Obtain licensed PCB photographs + YOLO labels (class ids from dataset.yaml).
- 2. Place files in data/vision/train|val|test/{images,labels} OR flat images/labels then split.
- 3. Copy boards.json.example → boards.json and map stems to board_id.
- 4. Copy PROVENANCE.template.json → PROVENANCE.json and fill license/rights.
- 5. python backend/scripts/vision_dataset_validate.py --root ../data/vision
- 6. Optionally: python backend/scripts/vision_dataset_validate.py --root ../data/vision --split
- 7. Never fabricate bounding boxes or commit private corpora without approval.
