# PCB Dataset Guide — Phase 8B

## Current state

The repository ships an **empty** YOLO layout under `data/vision/` plus class schema in `dataset.yaml`.  
There are **no** licensed real PCB photographs or labels in-tree.

Synthetic detection fixtures used in Phase 7C live in evaluation code / `qa-reports/vision/` — they are **not** real-world data.

## Required layout

```text
data/vision/
  dataset.yaml
  PROVENANCE.json          # from PROVENANCE.template.json
  boards.json              # from boards.json.example
  train|val|test/
    images/   *.jpg|png|…
    labels/   *.txt   # YOLO: class xc yc w h (normalized)
```

## Board-aware splits

Map every image stem → physical `board_id` in `boards.json`.  
Validation fails if the same board appears in more than one of train/val/test.

```bash
python backend/scripts/vision_dataset_validate.py --root ../data/vision
python scripts/phase8b_dataset_prepare.py
```

Optional flat-pool split (keeps boards together when `boards.json` is present):

```bash
python backend/scripts/vision_dataset_validate.py --root ../data/vision --split
```

## Licensing

Fill `PROVENANCE.json` before claiming real-world accuracy. Do not commit private customer boards without approval.

## What we never do

- Fabricate bounding boxes or class labels
- Treat empty folders as a validated detector
- Mix the same physical board across train and test
