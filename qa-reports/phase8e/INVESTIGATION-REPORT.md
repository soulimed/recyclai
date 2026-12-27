# Phase 8E — Detector performance investigation

**Generated:** 2026-12-19T11:26:01.530323+00:00
**Weights:** `pcb_improved_8d_best.pt` (Phase 8D improved; 8C/8D checkpoints preserved)
**Protocol:** held-out test, imgsz=416, IoU=0.5, operating conf≥0.25 — **no training**

## 1. Headline metrics

| Metric | Value |
|---|---:|
| Test images | 91 |
| GT boxes | 2542 |
| Pred boxes (conf≥0.25) | 406 |
| Precision | 0.43596059113300495 |
| Recall | 0.06963021243115657 |
| F1 | 0.12008141112618724 |
| mAP@50 (internal VOC) | 0.09463997899326755 |
| mAP@50:95 | 0.048178841769474456 |

### Ultralytics native (test split, imgsz 416)

| Metric | Value |
|---|---:|
| mAP@50 | 0.0772450882480309 |
| mAP@50:95 | 0.03487057980108803 |
| Precision | 0.14135981010506038 |
| Recall | 0.13954755010333014 |

| Class | AP@50 (Ultra) |
|---|---:|
| integrated_circuit | 0.2370 |
| resistor | 0.0680 |
| capacitor | 0.0461 |
| inductor | 0.1075 |
| connector | 0.0154 |
| diode | 0.0159 |
| transistor | 0.0384 |
| other | 0.0896 |

## 2. Per-class precision / recall / F1 / AP@50 (conf≥0.25, IoU 0.5)

| Class | TP | FP | FN | Precision | Recall | F1 | AP@50 |
|---|---:|---:|---:|---:|---:|---:|---:|
| integrated_circuit | 98 | 101 | 306 | 0.4925 | 0.2426 | 0.3250 | 0.2317 |
| resistor | 35 | 35 | 713 | 0.5000 | 0.0468 | 0.0856 | 0.0909 |
| capacitor | 7 | 12 | 725 | 0.3684 | 0.0096 | 0.0186 | 0.0909 |
| inductor | 0 | 0 | 51 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| connector | 1 | 6 | 197 | 0.1429 | 0.0051 | 0.0098 | 0.0455 |
| diode | 1 | 1 | 66 | 0.5000 | 0.0149 | 0.0290 | 0.0909 |
| transistor | 3 | 3 | 73 | 0.5000 | 0.0395 | 0.0732 | 0.0682 |
| other | 32 | 71 | 234 | 0.3107 | 0.1203 | 0.1734 | 0.1390 |

## 3. Confusion / FP / FN

Matching is **IoU-first** (any class). Cells are pred → GT (or `__background__`).

```json
{
  "other": {
    "inductor": 12,
    "other": 29,
    "transistor": 4,
    "diode": 2,
    "integrated_circuit": 3,
    "__background__": 41,
    "connector": 7,
    "capacitor": 4,
    "resistor": 1
  },
  "integrated_circuit": {
    "integrated_circuit": 94,
    "other": 28,
    "__background__": 49,
    "diode": 2,
    "inductor": 6,
    "connector": 4,
    "transistor": 9,
    "resistor": 3,
    "capacitor": 4
  },
  "resistor": {
    "resistor": 35,
    "integrated_circuit": 1,
    "__background__": 26,
    "capacitor": 5,
    "inductor": 1,
    "other": 1,
    "connector": 1
  },
  "connector": {
    "other": 1,
    "connector": 1,
    "__background__": 4,
    "capacitor": 1
  },
  "capacitor": {
    "capacitor": 7,
    "diode": 3,
    "other": 3,
    "__background__": 4,
    "integrated_circuit": 1,
    "connector": 1
  },
  "transistor": {
    "other": 1,
    "integrated_circuit": 1,
    "transistor": 2,
    "connector": 1,
    "diode": 1
  },
  "diode": {
    "__background__": 2
  }
}
```

- Same-class TP: **168**
- Wrong-class overlaps: **112**
- Background FP: **126**
- FN (unmatched GT): **2262**

**Dominant failure mode:** false negatives — especially resistors and capacitors (FN 713 / 725). Inductor is essentially undetected.

## 4. Visual examples

Green = ground truth, red = prediction. Saved under `qa-reports/phase8e/figures/`.

### Success (TP)

- `qa-reports/phase8e/figures/success_tp_00_PCBA_569.jpg`
- `qa-reports/phase8e/figures/success_tp_01_transistor44.jpg`
- `qa-reports/phase8e/figures/success_tp_02_PCBA_336.jpg`
- `qa-reports/phase8e/figures/success_tp_03_PCBA_175.jpg`
- `qa-reports/phase8e/figures/success_tp_04_PCBA_330.jpg`
- `qa-reports/phase8e/figures/success_tp_05_inductor44.jpg`

### Missed (FN)

- `qa-reports/phase8e/figures/fail_fn_00_HackRF.jpg`
- `qa-reports/phase8e/figures/fail_fn_01_pcb-vision-28.jpg`
- `qa-reports/phase8e/figures/fail_fn_02_pcb-vision-3.jpg`
- `qa-reports/phase8e/figures/fail_fn_03_pcb-vision-35.jpg`
- `qa-reports/phase8e/figures/fail_fn_04_pcb-vision-38.jpg`
- `qa-reports/phase8e/figures/fail_fn_05_pcb-vision-44.jpg`

### False positives

- `qa-reports/phase8e/figures/fail_fp_00_inductor13.jpg`
- `qa-reports/phase8e/figures/fail_fp_01_transistor51.jpg`
- `qa-reports/phase8e/figures/fail_fp_02_transistor44.jpg`
- `qa-reports/phase8e/figures/fail_fp_03_inductor10.jpg`
- `qa-reports/phase8e/figures/fail_fp_04_inductor64.jpg`
- `qa-reports/phase8e/figures/fail_fp_05_s22_front.jpg`

### Wrong-class overlaps

- `qa-reports/phase8e/figures/fail_wrong_class_00_inductor44.jpg`
- `qa-reports/phase8e/figures/fail_wrong_class_01_PCBA_148.jpg`
- `qa-reports/phase8e/figures/fail_wrong_class_02_inductor12.jpg`
- `qa-reports/phase8e/figures/fail_wrong_class_03_inductor64.jpg`

## 5. Weak classes: resistor, capacitor, inductor

| Class | Test GT | Median box area (norm) | Recall | TP | FP | FN |
|---|---:|---:|---:|---:|---:|---:|
| resistor | 748 | 0.00023 | 0.0468 | 35 | 35 | 713 |
| capacitor | 732 | 0.00026 | 0.0096 | 7 | 12 | 725 |
| inductor | 51 | 0.00289 | 0.0000 | 0 | 0 | 51 |

**Evidence-based reading:**

- R/C are the majority of boxes but occupy a tiny fraction of the image — at imgsz 416 many instances span only a few pixels after letterbox resize.
- Misses dominate over false alarms for R/C → detection sensitivity / resolution problem, not primarily over-prediction.
- Inductor: only 325 boxes corpus-wide. At **conf≥0.25** recall is **0** (0 TP / 51 FN). Ultralytics AP@50 ≈ **0.11** appears only on the full confidence curve (conf floor 0.001) — weak low-confidence signal, not a usable operating-point detector.
- Cross-class: many GT inductors are overlapped by `other` / `integrated_circuit` predictions (12 + 6 in the IoU-first matrix) → confused with larger packages.

## 6. 22→8 class mapping evaluation

- Core preserved: integrated_circuit, resistor, capacitor, inductor, connector, diode, transistor
- Collapsed into `other`: battery, button, buzzer, clock, display, fuse, heatsink, led, leds, pads, pins, potentiometer, relay, switch, transducer, transformer

14 of 22 source types map to `other` (LED, battery, switch, fuse, …). `other` therefore mixes visually dissimilar objects — raises FP rate and dilutes learning signal for true residual types.

`other` at operating point: P=0.311, R=0.120, FP=71, FN=234.

## 7. Dataset imbalance & annotation quality

| Class | Boxes (all splits) | Share |
|---|---:|---:|
| capacitor | 10620 | 35.8% |
| resistor | 10030 | 33.9% |
| integrated_circuit | 3300 | 11.1% |
| other | 2543 | 8.6% |
| connector | 1309 | 4.4% |
| transistor | 756 | 2.6% |
| diode | 746 | 2.5% |
| inductor | 325 | 1.1% |

- Unique resolutions sampled: **596** (inconsistent upstream capture).
- Quality gates: **PASSED** (integrity / board split) — they do **not** certify box tightness or inter-annotator agreement.
- Mixed upstream annotators (FICS-PCB, Kuo, PCB-Vision, CompDetect, …) → style/label noise risk.

## 8. Generalization & leakage

- Board-split repair: moved_pairs=57, quality=passed

- Board ids inferred from filenames — similar boards with different stems may still leak visually
- Consolidated multi-source corpus: train/test style shift (lighting, resolution, annotation conventions)
- Class-name-themed filenames (e.g. resistor*, inductor*) may correlate with class prevalence in splits
- Publisher splits originally leaked; repaired by majority-vote move — distribution may be uneven

## 9. Prioritized improvement plan (evidence-ranked)

| P | Action | Why (evidence) |
|---:|---|---|
| 1 | Raise effective resolution for tiny objects (train/infer imgsz ≥640; multi-scale or SAHI/tiling at inference) | Resistor/capacitor dominate GT but have tiny median area (R=0.0002, C=0.0003 of image). Recall is 0.047/0.010 — FN-dominated. |
| 2 | Address class imbalance (class weights / focal loss / controlled oversampling of minority boards; do not invent boxes) | Inductor has only 325 boxes corpus-wide and test recall 0.000 with 51 FN / 0 TP. |
| 3 | Revisit 22→8 mapping: split high-volume `other` subtypes (LED, switch, battery) OR train multi-label / hierarchical head; keep RECYCLAI product ontology via post-map | `other` has high FP (71) and mixed semantics from 16 collapsed source types. |
| 4 | Confidence / NMS calibration for dense PCBs (raise conf for display; class-aware NMS; soft-NMS) | Overall pred boxes >> useful TPs; IC FP≈TP (101 FP vs 98 TP). Cross-class confusions present. |
| 5 | Authorized local pretrained backbone (COCO yolov8n.pt) only if explicitly approved — still offline-copied, never silent hub pull | 8C from-scratch + 8D warm-start from weak 8C still underfits visual features on CPU schedule |
| 6 | Annotation audit on FN-heavy R/C images (missing/loose boxes) — fix only verified errors; never fabricate for metrics | Mixed upstream annotators; inconsistent resolutions; quality gates check integrity not box tightness |
| 7 | External held-out boards (different camera/lighting) for generalization claim; keep current test for model selection only once used for 8D promote | Board-id leakage repaired, but multi-source style shift and filename-board inference remain generalization risks |

### Do not do next (without evidence)

- More epochs alone at imgsz 256/416 without addressing tiny-object resolution
- Fabricating or densifying annotations just to raise metrics
- Silent hub weight downloads
- Claiming production accuracy from this internal test alone

## Artifacts

- `qa-reports/phase8e/investigation-latest.json`
- `qa-reports/phase8e/figures/`
- Ultralytics plots: `runs/vision/pcb_8e_test_eval/`
- Phase 8C/8D reports and checkpoints **unchanged**
