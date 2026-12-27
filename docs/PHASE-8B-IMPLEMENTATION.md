# Phase 8B — Real-World Data Integration and PCB Intelligence

**Date:** 2026-12-18  
**Scope:** Dataset preparation, vision evaluation gates, datasheet field extraction, material evidence quality, assistant tooling — **no platform rebuild**, no fabricated annotations or accuracy claims.

## Inventory (Step 1)

| Asset | Status |
|---|---|
| `data/vision/{train,val,test}/{images,labels}` | Layout present; **0** paired samples |
| `boards.json` | Missing (example provided) |
| `PROVENANCE.json` | Missing (template provided) |
| Local `.pt` / `VISION_YOLO_WEIGHTS` | **Absent** |
| Synthetic fixture metrics | Still under `qa-reports/vision/` (not real-world) |

## Delivered

1. **Dataset workflow** — provenance/board templates; `annotation_integrity`, provenance load, richer `dataset_statistics`; `scripts/phase8b_dataset_prepare.py`
2. **Vision evaluation** — `scripts/phase8b_vision_evaluation.py` (blocked without labels+weights; runs real metrics only when both exist; no silent download)
3. **Datasheet intelligence** — `documents` module active: `extract_datasheet_fields` / PDF helper; API `POST /components/{id}/datasheets/extract-text`
4. **Material evidence quality** — `evidence_quality_report`, review helper; API `GET /components/{id}/evidence-quality`; declarations record `source_location` / `synthetic_fixture`
5. **Assistant** — tools `get_evidence_quality`, `explain_datasheet_extraction`, `explain_pcb_detection_uncertainty`
6. **Tests** — `backend/tests/qa/test_phase8b_dataset_and_datasheet.py`

## Explicit non-claims

- No real PCB precision/recall/mAP (prerequisites missing).
- No new licensed corpora added.
- Mass is never inferred from package dimensions.
- Estimates are never auto-promoted to verified declarations.

## Reports

- `qa-reports/phase8b/dataset-prepare-latest.*`
- `qa-reports/phase8b/vision-evaluation-latest.*`
