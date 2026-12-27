# Phase 8C — Dataset acquisition & validation report

**Generated:** 2026-12-19  
**Status:** Dataset **imported** · Quality gates **PASSED** · Training readiness **BLOCKED** (deps/weights)

## 1. Dataset source and version

| Field | Value |
|---|---|
| Name | PCB Component Detection Consolidated Dataset |
| Aggregator | aryanstein (Kaggle) |
| Version | 1 |
| URL | https://www.kaggle.com/datasets/aryanstein/pcb-component-detection-consolidated-dataset/versions/1 |
| Local ZIP | `C:\Users\MohamedSouli\Downloads\archive.zip` (~2.62 GB) |
| Internal folder | `components_data_uncropped` |

## 2. License and attribution

| Field | Value |
|---|---|
| Kaggle card | **Apache 2.0** |
| Upstream | FICS-PCB, Kuo/GTRI, PCB-Vision, CompDetect, pcb-oriented-detection |
| Compliance | **Not certified.** Operator authorized Phase 8C academic use; upstream terms still require review for redistribution/commercial use |
| Provenance | `data/vision/PROVENANCE.json` states limitations explicitly |

## 3. Images actually imported

| Stage | Count |
|---|---|
| After import (paired) | 900 |
| After exact-duplicate removal | **897** |
| Skipped on import (no usable labels after remap) | 17 |

## 4. Annotations

**29,629** YOLO boxes after repair (29,669 before removing 3 duplicate images).

## 5. Component classes and distribution (RECYCLAI ontology)

22 source classes remapped → 8 RECYCLAI classes (extras → `other`):

| Class | Boxes |
|---|---|
| capacitor | 10,620 |
| resistor | 10,030 |
| integrated_circuit | 3,300 |
| other | 2,543 |
| connector | 1,309 |
| transistor | 756 |
| diode | 746 |
| inductor | 325 |

## 6. Train / validation / test (after board-aware repair)

| Split | Images | Labels |
|---|---|---|
| train | 714 | 714 |
| val | 92 | 92 |
| test | 91 | 91 |

Publisher splits were **not** kept as-is: leaking boards were moved by majority vote into a single split.

## 7. Board-level leakage

| Stage | Result |
|---|---|
| After raw import | **FAIL** — multiple boards (e.g. `00001`, ArduinoMega, Arty) spanned train/val/test |
| After `phase8c_repair_board_splits.py` + board prune | **PASS** — leakage `[]`; **715** unique board ids (718 before pruning stems of removed duplicates) |

## 8. Import and quality gate results

| Step | Result |
|---|---|
| Extract | OK → `data/vision/_downloads/kaggle-pcb-consolidated/` |
| Import | OK — remapped labels, `PROVENANCE.json`, `boards.json`, `IMPORT_LEDGER.json` |
| Exact duplicates | 3 groups removed (3 files) |
| `phase8c_dataset_quality.py` | **passed** (all required gates) |

## 9. Training readiness status

**blocked** — dataset gates **passed**, but:

1. `ultralytics` not installed (not auto-installed)  
2. No local `VISION_YOLO_WEIGHTS` `.pt`  

Training was **not** started.

## 10. Remaining blockers

1. Operator install of ultralytics when ready to train.  
2. Local YOLO weights path (or explicit from-scratch config) — no silent download.  
3. Legal review of upstream licenses before redistribution / commercial claims.  
4. Do not claim general real-world PCB detection accuracy until held-out eval is run and documented.

## 11. Recommended next step

Install ultralytics locally → set/pass a local `.pt` → run gated `vision_train.py` → evaluate on the held-out **test** split only → document limitations in `VISION-MODEL-EVALUATION.md`.

Do **not** start Phase 8D until that eval exists and license posture for your use case is clear.
