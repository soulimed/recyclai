# Vision dataset & model provenance — Phase 4A

## Layout

`data/vision/` with YOLO `train|val|test` images/labels and `dataset.yaml`.

Version tag: `vision-dataset-v0`.

## Integrity

- Pair image stem ↔ label `.txt`
- Class distribution statistics
- Duplicate SHA-256 groups
- Board-aware splits to reduce train/test leakage

```bash
cd backend
python scripts/vision_dataset_validate.py --root ../data/vision
```

## Licensing

Do not commit large corpora without approval. Do not use restricted photographs without rights clearance.

## Model provenance

| Artifact | Provenance |
|---|---|
| Demo detector | Project-owned; returns no boxes |
| Custom YOLO `.pt` | Operator-supplied; must be PCB-trained and licensed for use |
| Ultralytics package | Optional dependency; AGPL/enterprise terms apply to that project |
| PaddleOCR | Optional; install separately; engine marked `unavailable` if missing |

Record dataset version + model filename on each `PCBImageAnalysis`.
