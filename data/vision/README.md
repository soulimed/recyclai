# Vision dataset (Phases 4A / 8B)

YOLO layout for PCB component detection training and evaluation.

## Layout

```text
images/          # flat pool (optional)
labels/          # YOLO .txt matching stems
train/images|labels
val/images|labels
test/images|labels
dataset.yaml
boards.json      # stem → board_id (copy from boards.json.example)
PROVENANCE.json  # licensing/provenance (copy from PROVENANCE.template.json)
artifacts/       # runtime processed crops/overlays (gitignored ideally)
```

## Rules

- Do **not** commit large image corpora without approval.
- Verify licensing before adding board photographs (`PROVENANCE.json` required for real-world claims).
- Avoid train/test leakage: keep photos of the same physical board in one split (`boards.json`).
- Generic COCO YOLO is **not** a validated PCB detector for this project.
- Do **not** fabricate annotations. Empty folders are valid; accuracy claims are not.

## Commands

```bash
python backend/scripts/vision_dataset_validate.py --root ../data/vision
python scripts/phase8b_dataset_prepare.py
python scripts/phase8b_vision_evaluation.py
```

Dataset version tag: `vision-dataset-v0`
