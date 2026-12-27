# Phase 8J — Dataset source-quality audit

**Generated:** 2026-12-19T12:57:55.809347+00:00
**Note:** Classifications are recommendations only. Original dataset untouched.

Source families are inferred from filenames — the consolidated Kaggle pack does not ship per-image upstream tags. Classifications are recommendations only; nothing was deleted.

Totals: 897 images, 29629 boxes, 715 boards.

## Per-source family

### `fics_named_board`

- Likely upstream: FICS-PCB / named development boards
- Images: 20; boards: 14; boxes: 4009
- Objects/image median: 169.0 (mean 200.4, max 725)
- Class counts: `{"connector": 298, "resistor": 1347, "other": 506, "capacitor": 1528, "integrated_circuit": 208, "diode": 33, "transistor": 52, "inductor": 37}`
- Splits: `{"train": 12, "val": 6, "test": 2}`
- Flagged images (heuristic): 0
- **Recommendation:** `EXCLUDED_PENDING_LICENSE_OR_QUALITY_REVIEW` (confidence medium-high)
- Rationale: Named development boards likely FICS lineage — license review required before training inclusion.
- Supports full-board detection: conditional

### `fics_tiled`

- Likely upstream: FICS-PCB (tiled __1024__ crops)
- Images: 174; boards: 5; boxes: 6452
- Objects/image median: 36.0 (mean 37.1, max 199)
- Class counts: `{"resistor": 2820, "capacitor": 2814, "integrated_circuit": 648, "diode": 154, "other": 9, "connector": 3, "inductor": 4}`
- Splits: `{"train": 174}`
- Flagged images (heuristic): 0
- **Recommendation:** `EXCLUDED_PENDING_LICENSE_OR_QUALITY_REVIEW` (confidence medium-high)
- Rationale: Likely FICS-PCB tiles; upstream license not cleared for redistribution/commercial use. Many tiles sparsely labeled relative to visible content.
- Supports full-board detection: False

### `kuo_s_series`

- Likely upstream: pcb-component-detection (Kuo / GTRI) s*_front/back
- Images: 51; boards: 51; boxes: 7004
- Objects/image median: 103.0 (mean 137.3, max 479)
- Class counts: `{"capacitor": 3146, "resistor": 2976, "integrated_circuit": 448, "inductor": 133, "transistor": 135, "diode": 155, "other": 11}`
- Splits: `{"train": 41, "val": 5, "test": 5}`
- Flagged images (heuristic): 0
- **Recommendation:** `EXCLUDED_PENDING_LICENSE_OR_QUALITY_REVIEW` (confidence medium)
- Rationale: Attributed to Kuo/GTRI pack; upstream license review required. Dense boards but tiny objects.
- Supports full-board detection: conditional

### `oriented_class_crop`

- Likely upstream: pcb-oriented-detection (yuyi1005) class-named crops
- Images: 98; boards: 98; boxes: 108
- Objects/image median: 1.0 (mean 1.1, max 6)
- Class counts: `{"other": 45, "integrated_circuit": 1, "capacitor": 7, "resistor": 2, "diode": 13, "inductor": 20, "transistor": 20}`
- Splits: `{"train": 82, "val": 4, "test": 12}`
- Flagged images (heuristic): 0
- **Recommendation:** `REQUIRES_ANNOTATION_REVIEW` (confidence high)
- Rationale: Object-centric close-ups — useful for classification few-shots, poor proxy for full-board dense detection. Keep separate from full-board KPI.
- Supports full-board detection: False

### `other`

- Likely upstream: Unclassified residual stems
- Images: 27; boards: 20; boxes: 3434
- Objects/image median: 98.0 (mean 127.2, max 413)
- Class counts: `{"other": 563, "connector": 408, "resistor": 770, "capacitor": 1333, "integrated_circuit": 255, "transistor": 32, "diode": 41, "inductor": 32}`
- Splits: `{"train": 25, "test": 2}`
- Flagged images (heuristic): 0
- **Recommendation:** `REQUIRES_ANNOTATION_REVIEW` (confidence low)
- Rationale: Residual stems without clear upstream attribution.
- Supports full-board detection: unknown

### `pcb_vision`

- Likely upstream: PCB-Vision (Zenodo / arXiv)
- Images: 53; boards: 53; boxes: 1767
- Objects/image median: 26.0 (mean 33.3, max 188)
- Class counts: `{"integrated_circuit": 1245, "capacitor": 437, "connector": 85}`
- Splits: `{"train": 37, "val": 8, "test": 8}`
- Flagged images (heuristic): 27
- **Recommendation:** `REQUIRES_ANNOTATION_REVIEW` (confidence high)
- Rationale: Phase 8I visuals showed IC-centric labeling with many visible discretes unlabeled (e.g. pcb-vision-2). Do not treat unlabeled regions as confirmed background.
- Supports full-board detection: False

### `pcba`

- Likely upstream: CompDetect / Roboflow-like PCBA_*
- Images: 474; boards: 474; boxes: 6855
- Objects/image median: 11.0 (mean 14.5, max 293)
- Class counts: `{"inductor": 99, "other": 1409, "integrated_circuit": 495, "resistor": 2115, "capacitor": 1355, "transistor": 517, "diode": 350, "connector": 515}`
- Splits: `{"train": 343, "val": 69, "test": 62}`
- Flagged images (heuristic): 27
- **Recommendation:** `APPROVED_FOR_TRAINING` (confidence medium)
- Rationale: Dense multi-class labels on many boards; supports full-board detection conceptually. Caveat: extreme small-object density after letterbox; still needs multi-scale training.
- Supports full-board detection: True

## Visual samples

- `qa-reports/phase8j/figures/src_fics_tiled_train_00025__1024__2472___824.jpg`
- `qa-reports/phase8j/figures/src_fics_tiled_train_00001__1024__1648___0.jpg`
- `qa-reports/phase8j/figures/src_fics_named_board_train_ML365_Bottom.jpg`
- `qa-reports/phase8j/figures/src_fics_named_board_train_ArduinoMega_Bottom.jpg`
- `qa-reports/phase8j/figures/src_oriented_class_crop_train_battery3.jpg`
- `qa-reports/phase8j/figures/src_other_train_ML450_Top1.jpg`
- `qa-reports/phase8j/figures/src_other_train_SystemAce_Bottom.jpg`
- `qa-reports/phase8j/figures/src_pcb_vision_val_pcb-vision-2.jpg`
- `qa-reports/phase8j/figures/src_pcb_vision_train_pcb-vision-23.jpg`
- `qa-reports/phase8j/figures/src_pcba_train_PCBA_218.jpg`
- `qa-reports/phase8j/figures/src_pcba_train_PCBA_140.jpg`
- `qa-reports/phase8j/figures/src_kuo_s_series_val_s11_front3.jpg`
- `qa-reports/phase8j/figures/src_kuo_s_series_train_s8_back.jpg`

## Which sources can support full-board detection?

- **Best candidate now:** `pcba` (APPROVED_FOR_TRAINING with small-object caveats).
- **Not until relabel:** `pcb_vision`, `oriented_class_crop`.
- **Not until license (+ quality):** `fics_tiled`, `fics_named_board`, `kuo_s_series`.

