# Phase 8I — Root cause report

**Generated:** 2026-12-19T12:39:14.138439+00:00
**Phase type:** Investigation only (no training, no config optimization).

## Headline (what is actually wrong)

The detector fails primarily because **training never produced a strong enough representation** for dense, tiny PCB components on a heterogeneous multi-source corpus — not because of a single broken coordinate transform. Phase 8F–8H threshold/imgsz changes only redistributed a weak score mass (higher precision, still ~5% usable coverage).

Checkpoint hashes (unchanged by this phase): `{"before": {"8c": "f802e8b15bf5eb802ada290d15df6828840b1be38e004b6ad134c3dfd86c98f7", "8d": "6325c19f94bec016fedf85397f75a88dad6be5c2a314753e0da0e5982a6334e0", "active": "6325c19f94bec016fedf85397f75a88dad6be5c2a314753e0da0e5982a6334e0"}, "after": {"8c": "f802e8b15bf5eb802ada290d15df6828840b1be38e004b6ad134c3dfd86c98f7", "8d": "6325c19f94bec016fedf85397f75a88dad6be5c2a314753e0da0e5982a6334e0", "active": "6325c19f94bec016fedf85397f75a88dad6be5c2a314753e0da0e5982a6334e0"}, "unchanged": true, "dataset_canaries_unchanged": true}`

## Confirmed issues

### 1. Inadequate training recipe (scratch 8C → weak warm-start 8D under CPU/imgsz limits) — severity critical, confidence high

- Evidence for: 8C: 3 epochs @256 on 25% data from yolov8n.yaml with pretrained=false; val mAP50≈0.00018. 8D: 30 epochs warm-start peak val mAP50≈0.07913; test usable≈5.2% @640.
- Evidence against: Some IC detections work — the model is not random, but absolute performance remains far below task needs.
- Fix first?: Yes — any further threshold/imgsz tuning cannot create missing features.
- Recommended action: After approval: retrain with authorized pretrained backbone, higher effective resolution for small objects, and do not initialize from the failed 8C scratch weights.

### 2. Extreme small-object regime after full-frame letterbox — severity critical, confidence high

- Evidence for: 81.7% of all GT boxes have min side <16px at imgsz 416; 63.6% <8px. Resistors/capacitors dominate both count and tiny fraction. 8H showed only modest coverage gain from 416→640.
- Evidence against: ICs (larger) still only ~20% recall — size is not the sole failure mode.
- Fix first?: Yes, jointly with training (multi-scale / tiling as a data or inference strategy after approval).
- Recommended action: Design training and inference for small objects (crops/tiles with controlled duplication) once training is approved.

### 3. Severe class imbalance + heterogeneous `other` — severity high, confidence high

- Evidence for: R+C share 69.7% of boxes; max/min ratio 32.7; inductor/diode/transistor counts {'inductor': 325, 'diode': 746, 'transistor': 756, 'connector': 1309}; 15 upstream classes collapsed into `other`.
- Evidence against: Even majority classes (R/C) have very low recall — imbalance alone does not explain FN dominance.
- Fix first?: Partially — rebalance / split `other` when redesigning labels.
- Recommended action: Revisit ontology: keep `other` out of primary KPI or split it; use class weights / focal sampling when training resumes.

### 4. Multi-source annotation/style heterogeneity (dataset fitness) — severity high, confidence medium-high

- Evidence for: Five upstream sources; style-level usable coverage varies widely (Phase 8G: class_named_crop ~0%, pcb_vision higher, dense named_devboard near-zero recall on large GT boards).
- Evidence against: Board-id leakage was repaired in 8C; most boxes are valid YOLO. Audit found 182 mild + 30 severe out-of-bounds boxes (≈0.7% of labels) — not enough alone to explain 89% misses.
- Fix first?: Strategic — decide corpus suitability before more training.
- Recommended action: Curate a consistent full-board subset or new dataset; treat class-named crops separately from full-board detection.

### 5. Production preprocess skew vs training/eval — severity medium, confidence high

- Evidence for: VisionService applies denoise/contrast/sharpen before YOLO; 8C–8H training and eval use raw images.
- Evidence against: Held-out metrics are already poor on raw images — skew is secondary to weak weights.
- Fix first?: No (after model quality); align preprocess when deploying a better model.
- Recommended action: Match train/eval/serve preprocessing; disable cosmetic filters for detection or bake them into training.

### 6. Precision profile suppresses recall (operational, not root of weak features) — severity medium, confidence high

- Evidence for: 8G: raising conf improved P but cut usable coverage; raw model still low recall even at conf 0.25 (8E).
- Evidence against: N/A — this is intentional post-processing, not a training bug.
- Fix first?: No — do not chase thresholds before features exist.
- Recommended action: Keep human-review gates; retune profiles only after a stronger checkpoint.

## Hypotheses (not fully confirmed)

### 7. Incomplete / style-dependent labeling on some upstream boards — confirmed for sampled boards, severity high, confidence medium-high

- Evidence for: GT overlay `figures/gt_val_pcb-vision-2.jpg` shows dense IC boxes but **almost no resistor/capacitor/diode labels** despite many visible discretes. Tiled crops (e.g. `gt_train_00001__1024__0___0.jpg`) sometimes label only 1–2 parts while most of the frame is unlabeled casing. This is source-convention drift, not YOLO parse failure.
- Evidence against: Other boards (e.g. `gt_train_PCBA_218.jpg`) are densely labeled for R/C/transistor — incompleteness is not universal.
- Recommended action: Per-source labeling completeness audit before any new training; do not auto-correct; consider excluding under-labeled styles from the detection KPI set.


## Why previous training was weak

1. 8C from-scratch, 3 epochs, imgsz 256, 25% fraction → unusable seed.
2. 8D warm-started that seed on CPU at imgsz 416; peak val mAP50 ≈ 0.08.
3. Extreme class imbalance + tiny objects after letterbox (majority of R/C boxes).
4. Heterogeneous upstream annotation styles in one 8-class ontology.
5. Later phases optimized thresholds/resolution without changing the learned features.

## What to fix first (recommendation only — awaiting approval)

1. **Data fitness for the task:** decide whether this consolidated Kaggle pack can support full-board SMD inventory; if yes, plan denser/consistent labels and possibly multi-scale crops; if no, acquire a purpose-built corpus.
2. **Training recipe:** do not warm-start from the 8C scratch failure; use a legitimate authorized pretrained backbone (when approved) + sufficient resolution for small objects.
3. **Only then** revisit inference tiling / thresholds.

## Is the current dataset suitable?

Partially suitable as a **bootstrap / research corpus**, not as a production-ready full-board SMD inventory dataset. Geometry is mostly valid and remapping is correct, but object scale, class imbalance, heterogeneous `other`, and mixed upstream styles make the intended dense detection task poorly matched to full-frame YOLOv8n@416/640 training as executed. Expecting high usable coverage from this setup without data/training redesign is unrealistic.

## Generalization notes

Wide board-to-board variance and style gaps (class_named_crop ~0 usable; pcb_vision higher mean usable than dense named_devboard) suggest the model partially fits dataset visual styles rather than learning robust SMD appearance. No external PCB set was evaluated — do not claim external generalization.

### Style summary (from Phase 8G test)

```json
{
  "pcba": {
    "boards": 62,
    "gt_boxes": 907,
    "mean_usable_coverage_pct": 5.366644211503679,
    "mean_f1": 0.25768774502563296,
    "zero_recall_boards": 27
  },
  "pcb_vision": {
    "boards": 8,
    "gt_boxes": 242,
    "mean_usable_coverage_pct": 17.772869022869024,
    "mean_f1": 0.27205476060155864,
    "zero_recall_boards": 1
  },
  "other": {
    "boards": 7,
    "gt_boxes": 850,
    "mean_usable_coverage_pct": 3.3768611963200565,
    "mean_f1": 0.07224928993517386,
    "zero_recall_boards": 1
  },
  "named_devboard": {
    "boards": 2,
    "gt_boxes": 531,
    "mean_usable_coverage_pct": 1.379078612485344,
    "mean_f1": 0.027010605391073795,
    "zero_recall_boards": 0
  },
  "class_named_crop": {
    "boards": 12,
    "gt_boxes": 12,
    "mean_usable_coverage_pct": 0.0,
    "mean_f1": null,
    "zero_recall_boards": 0
  }
}
```

## Artifacts

- `DATASET-ANNOTATION-AUDIT.md`
- `TRAINING-EFFECTIVENESS-REPORT.md`
- `INFERENCE-PIPELINE-AUDIT.md`
- `ROOT-CAUSE-METRICS.json`
- figures under `qa-reports/phase8i/figures/`

**Do not start Phase 9 / training until this investigation is reviewed and approved.**
