# Phase 8I — Dataset & annotation audit

**Generated:** 2026-12-19T12:39:14.138439+00:00
**Constraint:** Annotations and images were not modified.

## Corpus

- Provenance: `kaggle-pcb-component-detection-consolidated-v1`
- Upstream sources: pcb-oriented-detection (Kaggle yuyi1005), pcb-component-detection (Kuo / GTRI project site), FICS-PCB (Trust-Hub / research publication), PCB-Vision (Zenodo / arXiv), CompDetect (Roboflow Universe dataset-lmrsw)
- License note: Apache-2.0 (Kaggle card); upstream licenses NOT fully cleared
- Annotator: Mixed upstream annotators (consolidated pack)

## Split / box counts

| Split | Images | Labels | Boxes |
|---|---:|---:|---:|
| train | 714 | 714 | 23762 |
| val | 92 | 92 | 3325 |
| test | 91 | 91 | 2542 |
| **total boxes** |  |  | **29629** |

- Empty labels: 0
- Unpaired images: 0; unpaired labels: 0
- Integrity issue counts: `{"box_out_of_bounds_severe": 30, "box_out_of_bounds_mild": 182}`

## Class distribution

| Class | Count |
|---|---:|
| capacitor | 10620 |
| resistor | 10030 |
| integrated_circuit | 3300 |
| other | 2543 |
| connector | 1309 |
| transistor | 756 |
| diode | 746 |
| inductor | 325 |

- Resistor+capacitor share: **69.7%**
- Max/min class count ratio: **32.7**
- Rare classes: `{"inductor": 325, "diode": 746, "transistor": 756, "connector": 1309}`

## 22→8 class remap

- All alias mappings match expected RECYCLAI targets: **True**
- Collapsed into `other`: battery, button, buzzer, clock, display, fuse, heatsink, led, pads, pins, potentiometer, relay, switch, transducer, transformer

**Assessment:** Remap is mechanically correct. The `other` class is intentionally heterogeneous (battery, button, LED, pads, pins, display, …), which makes a coherent visual prototype hard to learn.

## Box geometry

- Norm width summary: `{"n": 29629, "min": 0.0024319066147859923, "p10": 0.006419573643410852, "p25": 0.009689922480620155, "median": 0.0188953488372093, "p75": 0.04249063670411985, "p90": 0.1026890756302521, "p95": 0.16667444305924417, "max": 1.0, "mean": 0.04686249058301104}`
- Norm height summary: `{"n": 29629, "min": 0.003324468085106383, "p10": 0.009333333333333332, "p25": 0.013428451531682753, "median": 0.02303754266211604, "p75": 0.05155230468749997, "p90": 0.11280462585034016, "p95": 0.18988092592592576, "max": 1.0, "mean": 0.05321683055136675}`
- Area % of image: `{"n": 29629, "min": 0.0019403510224356322, "p10": 0.006222346220070002, "p25": 0.01460114144382813, "median": 0.05126136893777865, "p75": 0.2110071856269837, "p90": 1.0075056788232786, "p95": 2.6328634125546007, "max": 99.02970297029702, "mean": 0.9274156969964725}`
- Micro boxes (<0.05% area): 14537 (49.1%) by class `{"capacitor": 7394, "resistor": 5567, "diode": 197, "other": 470, "integrated_circuit": 399, "transistor": 279, "inductor": 95, "connector": 136}`
- Huge boxes (>40% area): 145

## Object size after letterbox

After YOLO letterbox (scale=imgsz/max(H,W)), count boxes with min(side_px) < 8 (tiny) or < 16 (small).

| imgsz | tiny (<8px min side) | % | small (<16px) | % |
|---:|---:|---:|---:|---:|
| 416 | 18844 | 63.6 | 24208 | 81.7 |
| 640 | 13195 | 44.5 | 20958 | 70.7 |

### Per-class tiny@416

```json
{
  "integrated_circuit": 997,
  "resistor": 7588,
  "capacitor": 8595,
  "inductor": 110,
  "connector": 299,
  "diode": 248,
  "transistor": 298,
  "other": 709
}
```

## Style mix (images)

`{"tiled_crop": 174, "named_devboard": 70, "other": 51, "pcba": 474, "class_named_crop": 75, "pcb_vision": 53}`

## Visual GT samples

- `qa-reports/phase8i/figures/gt_train_PCBA_218.jpg`
- `qa-reports/phase8i/figures/gt_test_PCBA_154.jpg`
- `qa-reports/phase8i/figures/gt_val_pcb-vision-2.jpg`
- `qa-reports/phase8i/figures/gt_train_pcb-vision-40.jpg`
- `qa-reports/phase8i/figures/gt_train_ML365_Bottom.jpg`
- `qa-reports/phase8i/figures/gt_val_s11_front3.jpg`
- `qa-reports/phase8i/figures/gt_train_00025__1024__2472___824.jpg`
- `qa-reports/phase8i/figures/gt_train_00025__1024__1648___824.jpg`
- `qa-reports/phase8i/figures/gt_train_button1.jpg`
- `qa-reports/phase8i/figures/gt_train_button10.jpg`
- `qa-reports/phase8i/figures/gt_train_00001__1024__0___0.jpg`
- `qa-reports/phase8i/figures/gt_train_00001__1024__0___1648.jpg`
- `qa-reports/phase8i/figures/gt_train_00025__1024__2472___1648.jpg`
- `qa-reports/phase8i/figures/gt_train_00001__1024__0___2472.jpg`
- `qa-reports/phase8i/figures/gt_train_Arty_Bottom.jpg`
- `qa-reports/phase8i/figures/gt_train_00001__1024__0___3296.jpg`

## Annotation issues (not auto-corrected)

- Mixed upstream annotators → convention drift across PCBA / PCB-Vision / tiled crops / class-named close-ups.
- Class-named crops (e.g. `button1`) may teach object-centric close-ups unlike full-board density.
- **Visual confirmation of under-labeling on some boards:** `figures/gt_val_pcb-vision-2.jpg` — ICs boxed, most discretes unlabeled; some tiled crops label only 1–2 parts.
- Other boards are densely labeled (`figures/gt_train_PCBA_218.jpg`) — incompleteness is source-dependent.
- Integrity: 182 mild + 30 severe out-of-bounds boxes (~0.7%); no mass coordinate corruption. Remaining risk is semantic/completeness, not YOLO format breakage.
