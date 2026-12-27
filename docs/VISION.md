# PCB Vision — Phase 4A

## Scope

Photograph → preprocess → detect → crop → OCR → structured detections for later Phase 2 identification.

**Vision does not chemically identify materials.** Detection confidence, OCR confidence, and component-identification confidence remain separate.

## Modes

| Mode | Behaviour |
|---|---|
| `demo` | No `VISION_YOLO_WEIGHTS` (or missing file). Pipeline runs; **zero detections**; nothing invented. |
| `custom_weights` | Local PCB-trained `.pt` loaded via Ultralytics. |

Generic COCO YOLO is **not** used as validated PCB detection.

Weights are **never downloaded automatically**.

## Package layout

```text
backend/app/modules/vision/
  preprocessing/  detection/  classification/  cropping/
  ocr/  dataset/  evaluation/  schemas/  service.py
```

## OCR statuses

`CONFIRMED_TEXT` · `LOW_CONFIDENCE_TEXT` · `NO_TEXT_FOUND` · `UNREADABLE` · `UNAVAILABLE`

Characters are never invented.

## Training

Explicit only:

```bash
cd backend
python scripts/vision_train.py --data ../data/vision/dataset.yaml --epochs 50
```

## Dataset

See `data/vision/README.md` and `docs/VISION-DATASET.md`.
