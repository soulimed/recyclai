# Vision weights

Runtime checkpoints live under `data/vision/weights/` (gitignored `*.pt`).

- `active.pt` — checkpoint loaded by the API when `VISION_YOLO_WEIGHTS` is unset
- `pcb_baseline_8c_best.pt` — Phase 8C baseline copy

Do not commit large `.pt` files. Do not silently download hub weights into the app.
