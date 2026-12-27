# Phase 8C — Baseline training & evaluation report

**Generated:** 2026-12-19  
**Claim:** Controlled **baseline** only — **not** general real-world PCB detection accuracy.

## 1. Dependencies

| Package | Version |
|---|---|
| Python | 3.13.2 |
| torch | 2.16.0+cpu |
| ultralytics | 8.3.253 |
| CUDA | **False** (CPU only) |
| Free RAM at prep | ~1.2–1.7 GB (constrained) |

Installed into `backend/.venv` via `requirements-vision.txt` + CPU torch wheel. **No silent `.pt` hub download.**

## 2. Model initialization

| Field | Value |
|---|---|
| Architecture | YOLOv8n (`yolov8n.yaml`) |
| Init | **From scratch** (`pretrained=False`) |
| Missing prerequisite if offline .pt desired | Official `yolov8n.pt` pretrained backbone — **not** downloaded (policy) |

## 3. Dataset

| Field | Value |
|---|---|
| Version | kaggle-pcb-component-detection-consolidated-v1-remapped |
| Fingerprint (sha256 of split/name:size) | `10e3386cc1a65ccf900bccf48c0b7f08b5db73308245bf40843b9286cbfb192f` |
| Train/val/test images | 714 / 92 / 91 |

## 4. Training parameters (baseline)

| Param | Value |
|---|---|
| epochs | 3 |
| imgsz | 256 |
| batch | 1 |
| fraction | 0.25 of train |
| device | cpu |
| workers | 0 |
| seed | 42 |
| duration | ~0.03 hours |

Run dir: `runs/vision/pcb_baseline_8c/`  
Checkpoint: `data/vision/weights/active.pt` (6.2 MB)

## 5. Validation metrics (during train, val split)

Best checkpoint (Ultralytics val on **val** set):

| Metric | Value |
|---|---|
| Precision | ~0.00035 |
| Recall | ~0.004 |
| mAP50 | ~0.00018 |
| mAP50-95 | ~5e-5 |

Expected near-zero: from-scratch + 3 epochs + 25% data + imgsz 256.

## 6. Held-out **test** evaluation

| Metric | Value |
|---|---|
| Ultralytics mAP50 | **0.00047** |
| Ultralytics mAP50-95 | **0.00012** |
| Ultralytics precision | **0.25** |
| Ultralytics recall | **0.0098** |
| Internal IoU@0.5 P/R/F1 | 0.29 / 0.0028 / 0.0055 |
| Pred boxes / GT boxes | 24 / 2542 |

Weak classes: resistor, capacitor, IC, diode essentially undetected. Slight inductor/other signal only.

**Do not advertise these as product accuracy.**

## 7. Integration

- `ModelRegistry` loads `VISION_YOLO_WEIGHTS` or `data/vision/weights/active.pt`
- Demo fallback preserved when no checkpoint
- Detection still separate from identity / materials

## 8. Next technical step (optional)

Longer train: `fraction=1.0`, `epochs≥50`, `imgsz=640`, larger batch if RAM allows — still from-scratch **or** with an **explicitly authorized** local pretrained `.pt`.
