# Dataset Source Review — Phase 8C

**Purpose:** Compare candidate PCB / component datasets for RECYCLAI.  
**Policy:** No automatic download. Public availability ≠ unrestricted license. Operator must review terms before any local import.

## Comparison

| Dataset | Source | License (as published) | Academic use | Commercial | Images / boards | Annotation | Classes / focus | Limitations | Access |
|---|---|---|---|---|---|---|---|---|---|
| **FICS-PCB** | University of Florida FICS; [trust-hub.org](https://trust-hub.org/#/data/fics-pcb); paper ePrint 2020/366 | Check Trust-Hub terms (registration often required) | Typically research-oriented; **confirm on download portal** | **Do not assume** | ~9,912 images / 31 boards; ~77k components | Component boxes | Multi-type components; illumination/scale/sensor variation | Access control; class mapping to RECYCLAI `dataset.yaml` needed | Manual request / portal |
| **PCB-DSLR** | TU Wien CVL; [Zenodo 3886553](https://zenodo.org/records/3886553) | Creative Commons Attribution 4.0 (Zenodo); site also says non-commercial research | Yes (with attribution) | **Restricted / non-commercial** per project page wording — reconcile CC-BY vs site text before commercial product use | 748 images / 165 boards | PCB segmentation + **IC** boxes (~9,313) | IC-focused (not full R/C taxonomy) | IC-only; high-res DSLR; recycling context | Manual download (multi-part) |
| **DeepPCB** | Tang et al.; HF `KeenForgeAI/DeepPCB-corrected` | **MIT** (upstream) | Yes | Generally yes under MIT — still attribute | ~1,499 tested + templates | Defect boxes (YOLO available in corrected release) | **Defects** (open/short/…) — **not** component classes | Wrong task for component ID; near-duplicate templates by design | Manual clone/download |
| **Kuo / GTRI PCB Component Detection** | Chia-Wen Kuo et al. (WACV 2019); project site | **License not clearly stated** on project page | Unclear without written permission | Unclear | ~47–48 high-res boards; ~62k instances; 31 types | Dense component boxes | Broad component types; skewed R/C | License risk; class remapping | Manual download from author site |
| **Kaggle “PCB Component Detection Consolidated”** | Aggregator (Apache 2.0 **on Kaggle card**) combining FICS / Kuo / PCB-Vision / others | **Apache 2.0** claimed for the consolidated package — **upstream licenses may still apply** | Likely yes if aggregation license holds | Review upstream | Combined YOLO | Mixed | Heterogeneous class schemes | License stack risk; class mismatch; provenance diluted | Manual Kaggle download |
| **Dataset Ninja / Kaggle PCB Component Detection (CC0)** | Dataset Ninja listing | **CC0 1.0** (per Dataset Ninja) | Yes | Yes under CC0 | ~1,410 images; 9 classes; some unlabeled | Boxes | cap*/resistor/MOSFET/… — names differ from RECYCLAI | Class ontology mismatch; verify original provenance | Manual download |
| **pcb-board-component v2** | Roboflow Universe `pcbboard`; [dataset/2](https://universe.roboflow.com/pcbboard/pcb-board-component/dataset/2) | **CC BY 4.0** (published on Universe) | Yes (with attribution) | Yes under CC BY 4.0 (attribution required) | **1249** images (train 1148 / val 59 / test 42); ~675 unique before declared augmentations | YOLO boxes | 8 classes incl. resistor, capacitor, diode, transistor, LED, connector | 640×640 stretch; flip/rotation augmentations inflate count; no native board ids; class remap needed (LED→`other`) | Roboflow API key **or** manual YOLOv8 zip; import via `scripts/phase8c_import_roboflow_pcbboard.py` |

## Fitness for RECYCLAI Phase 8C

| Need | Best-fit candidates | Notes |
|---|---|---|
| Component detection (multi-class) | **pcb-board-component v2 (authorized)**, FICS-PCB, Kuo, CC0 Kaggle | Remap classes → `dataset.yaml`; prefer authorized Roboflow source first |
| Recycling-oriented IC detection | PCB-DSLR | IC-only; good board count |
| Defect inspection | DeepPCB | **Out of scope** for component ID / Visual BOM |
| Segmentation | PCB-DSLR masks | Optional; not required for YOLO detection gates |

## Decision for this phase

**Operator-authorized corpus (2026-12-19):** Kaggle **PCB Component Detection Consolidated Dataset** v1  
(`aryanstein` / local `archive.zip` → `components_data_uncropped`).

| Field | Recorded fact |
|---|---|
| Kaggle card license | **Apache 2.0** (aggregator packaging) |
| Upstream | FICS-PCB, Kuo/GTRI, PCB-Vision, CompDetect, pcb-oriented-detection — **not fully cleared** |
| Compliance claim | **Not** claiming full upstream legal clearance; academic Phase 8C use authorized by operator |
| Import | `scripts/phase8c_import_kaggle_consolidated.py` + board-split repair |

Roboflow `pcb-board-component` v2 remains a documented alternative (CC BY 4.0) but is **not** the imported corpus.

```powershell
.\backend\.venv\Scripts\python.exe scripts\phase8c_import_kaggle_consolidated.py `
  --i-authorize-kaggle-consolidated `
  --zip "C:\Users\MohamedSouli\Downloads\archive.zip" `
  --clear-dest
.\backend\.venv\Scripts\python.exe scripts\phase8c_repair_board_splits.py
.\backend\.venv\Scripts\python.exe scripts\phase8c_dataset_quality.py
```

## Recommended next steps

1. Legal review of FICS-PCB / Kuo terms before redistribution or commercial product claims.  
2. Install ultralytics + supply local `.pt` only when ready to train (no silent download).  
3. After train: held-out eval with documented limitations — no general accuracy claims.
