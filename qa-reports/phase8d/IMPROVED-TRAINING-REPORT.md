# Phase 8D — Improved training report

**Generated:** 2026-12-19  
**Run:** `runs/vision/pcb_improved_8d`  
**Candidate:** `data/vision/weights/pcb_improved_8d_best.pt`

## Hardware (this workstation)

| Resource | Observed |
|---|---|
| CPU | 13th Gen Intel Core i7-1370P |
| RAM | ~15.7 GB total (training constrained; small free headroom) |
| GPU | Intel UHD Graphics only — **no CUDA** |
| Torch | `2.16.0+cpu`, Ultralytics `8.3.253` |

**Bottleneck:** CPU + limited free RAM. Full imgsz 640 / large batch is impractical. Chosen compromise: imgsz **416**, batch **2**, workers **0**, full train fraction.

## Configuration (reproducible)

| Setting | Phase 8C baseline | Phase 8D improved |
|---|---|---|
| Init | `yolov8n.yaml` from scratch | Local `pcb_baseline_8c_best.pt` warm-start |
| Hub `.pt` download | None | None (`YOLO_OFFLINE=1`) |
| Epochs | 3 | 30 (patience 10) |
| Fraction | 0.25 | 1.0 |
| imgsz | 256 | 416 |
| Batch | 1 | 2 |
| Device | cpu | cpu |
| lr0 | default | 0.005 |
| Seed | 42 | 42 |

Wall clock ≈ **1.5 h** (exit 0). Final val mAP50 (epoch 29 peak) ≈ **0.079** on the training val split.

## Policy compliance

- No fabricated annotations.
- No silent pretrained weight download.
- Phase 8C baseline checkpoint retained at `pcb_baseline_8c_best.pt`.
- `active.pt` updated only after held-out test improvement (see evaluation comparison).

## Meta

See `runs/vision/pcb_improved_8d/recyclai_train_meta.json` and `qa-reports/phase8d/improved-train-launch.json`.
