# Vision Evaluation Report — Phase 7C

**Generated:** 2026-12-18T19:52:18.525840+00:00
**Dataset version:** `vision-dataset-v0`
**Weights available:** `False`
**Paired labelled samples in dataset tree:** 0

## Detection (labelled synthetic fixture)
- precision=0.75
- recall=1.0
- f1=0.8571428571428571
- mAP50=1.0
- mAP50_95=0.7333333333333333
- tp/fp/fn=3/1/0

## OCR
- CER=0.05555555555555555
- WER=0.3333333333333333
- exact=0.6666666666666666

## Component matching
- top1_accuracy=0.6666666666666666

## Limitations
- Synthetic fixtures are labelled explicitly — not real PCB photographs.
- Without VISION_YOLO_WEIGHTS, real inference accuracy is not evaluated.
- Detection, OCR, identification, and material verification remain separate stages.
- mAP/F1 on fixtures do not certify field performance.
