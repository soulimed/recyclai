# Vision Training Guide — Phase 8C / 8D

## Dependencies (project venv)

```powershell
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-vision.txt
.\backend\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
```

Pinned stack used here: `torch 2.16.0+cpu`, `ultralytics 8.3.253`. CUDA: not available on this workstation (Intel UHD only).

## Policy

- Dataset quality gates must **pass** (`RECYCLAI_REQUIRE_DATASET_GATES=1`).
- **No silent `.pt` downloads.** Use `yolov8n.yaml` (from-scratch) or an existing **local** checkpoint.
- Set `YOLO_OFFLINE=1` during train/eval.
- Promote `active.pt` only when held-out test mAP50 beats the retained baseline.
- Visual detection class ≠ component identity; material composition is never inferred from an image alone.

## Phase 8C baseline (smoke test — retained)

```powershell
.\backend\.venv\Scripts\python.exe scripts\phase8c_baseline_train.py
```

Defaults: 3 epochs, imgsz 256, batch 1, fraction 0.25, CPU, from-scratch `yolov8n.yaml`.

Artifacts:

- Run: `runs/vision/pcb_baseline_8c/`
- Frozen baseline weights: `data/vision/weights/pcb_baseline_8c_best.pt`
- Eval: `qa-reports/phase8c/baseline-eval-latest.md`
- Held-out test mAP50 ≈ **0.0005** (not a usable detector)

## Phase 8D improved train (warm-start from local 8C)

Hardware-aware CPU config: imgsz 416, batch 2, fraction 1.0, 30 epochs, patience 10, lr0 0.005.

```powershell
$env:YOLO_OFFLINE='1'
.\backend\.venv\Scripts\python.exe scripts\phase8d_improved_train.py
.\backend\.venv\Scripts\python.exe scripts\phase8d_compare_and_promote.py
```

Artifacts:

- Run: `runs/vision/pcb_improved_8d/`
- Candidate: `data/vision/weights/pcb_improved_8d_best.pt`
- Active (if promoted): `data/vision/weights/active.pt`
- Registry: `data/vision/MODEL_REGISTRY.json`
- Reports: `qa-reports/phase8d/`

Measured held-out improvement (Ultralytics test): mAP50 **0.0658** vs baseline **0.0005**.

## Manual train

```powershell
cd backend
$env:YOLO_OFFLINE='1'
$env:RECYCLAI_REQUIRE_DATASET_GATES='1'
.\.venv\Scripts\python.exe scripts\vision_train.py `
  --data ..\data\vision\dataset.yaml `
  --model ..\data\vision\weights\pcb_baseline_8c_best.pt `
  --epochs 50 --imgsz 416 --batch 2 --device cpu --fraction 1.0 `
  --patience 10 --lr0 0.005 `
  --project ..\runs\vision --name pcb_manual
```

For from-scratch (no warm-start): `--model yolov8n.yaml` only — never a missing hub `.pt` path.

## Held-out evaluation

```powershell
.\backend\.venv\Scripts\python.exe scripts\phase8c_evaluate_checkpoint.py
# or: ... path\to\best.pt
```

## Inference integration

`ModelRegistry` loads:

1. `VISION_YOLO_WEIGHTS` if set and file exists  
2. else `data/vision/weights/active.pt` if present  
3. else demo mode (no fabricated detections)

### Phase 8F inference profiles (no retraining)

| Env | Meaning |
|---|---|
| `VISION_INFERENCE_PROFILE=precision_v1` | Val-selected precision profile (default) |
| `VISION_INFERENCE_PROFILE=baseline_v1` | Legacy conf=0.25 / iou=0.45 |

Profiles live under `data/vision/inference_profiles/`. They post-filter YOLO outputs (global/class confidence, NMS, duplicate suppression) and keep an uncertain **review band** (`REQUIRES_REVIEW`) below the accept threshold.

Detection remains separate from component identity / material composition. Demo fallback is preserved when weights are absent.

Re-select thresholds on **validation** only:

```powershell
$env:YOLO_OFFLINE='1'
.\backend\.venv\Scripts\python.exe scripts\phase8f_precision_optimize.py
```

## Honesty

- Phase 8C metrics are near-zero by design (smoke schedule).
- Phase 8D shows **measurable** held-out gains vs that baseline; absolute mAP remains low.
- Do **not** claim general real-world PCB detection accuracy without further data, GPU training, and license clearance.
