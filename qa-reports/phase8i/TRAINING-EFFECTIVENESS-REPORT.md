# Phase 8I — Training effectiveness

**Generated:** 2026-12-19T12:39:14.138439+00:00
**Constraint:** Checkpoints and run directories were read only.

## Configurations

| Run | Init | Epochs | imgsz | batch | fraction | pretrained flag |
|---|---|---:|---:|---:|---:|---|
| 8C baseline | `yolov8n.yaml` from scratch | 3 | 256 | 1 | 0.25 | false |
| 8D improved | warm-start `pcb_baseline_8c_best.pt` | 30 | 416 | 2 | 1.0 | false |

## 8C results.csv

- Epochs logged: 3
- Best mAP50: 0.00018 (epoch 1)
- Train box/cls first→last: 2.49326→2.36658 / 2.91047→2.61083
- Val cls first→last: 5.69032→425.223

**Interpretation:** 8C was a short from-scratch CPU run at tiny imgsz/partial data. Val cls loss exploded (hundreds) while mAP stayed ≈0 — features were not learned usefully.

## 8D results.csv

- Epochs logged: 30
- Best mAP50: **0.07913** (epoch 29)
- Best P/R (Ultra val): 0.1767 / 0.13184
- Train box/cls first→last: 4.28229→2.26927 / 4.76509→2.29907
- Val box/cls first→last: 3.85166→2.36691 / 5.5958→2.47938

**Interpretation:** Losses decreased and val mAP rose to ~0.08 — training made progress but saturated at a very low absolute level. No classic late-stage overfitting spike (val mAP still near peak at epoch 29–30); the ceiling itself is the problem.

## Split comparison (same evaluator, precision_v1 accepted tier)

| Split | imgsz | Precision | Recall | F1 | Usable% | GT |
|---|---:|---:|---:|---:|---:|---:|
| train | 640 | 0.6948480845442536 | 0.08854473529164211 | 0.15707353490108247 | 8.854473529164212 | 23762 |
| val | 640 | 0.6460176991150443 | 0.043909774436090225 | 0.0822303576457336 | 4.150375939849624 | 3325 |
| test | 640 | 0.6180257510729614 | 0.05664830841856806 | 0.10378378378378379 | 5.2321007081038555 | 2542 |

Notes:
- Train metrics use the same post-profile accepted matching as val/test (not training-loss proxies).
- Test numbers are documented evaluation only — **not** used for configuration selection in this phase.

## Class learning

From Phase 8H test @640 precision_v1 accepted: IC recall ~0.21; resistor ~0.05; capacitor ~0.01; inductor/diode/transistor ≈0 accepted TPs. Rare and small classes were never effectively learned.

## From-scratch + warm-start contribution

Confirmed: 8C from-scratch without ImageNet/COCO init produced a near-useless seed. 8D warm-start inherited that weak inductive bias and, under CPU/imgsz constraints, could only climb to ~8% val mAP50 — insufficient for dense SMD detection.
