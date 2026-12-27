# Manufacturer Evidence Coverage — Phase 8C

## Goal

Expand **manufacturer-backed** declarations without auto-verifying extractions or changing Phase 5 estimation math.

## Coverage tiers

| Tier | Meaning |
|---|---|
| `verified_declaration` | Verified material rows present |
| `declaration_present_unverified_or_mapped` | Structured declaration ingested; not fully verified |
| `datasheet_extraction_only` | Datasheet text fields extracted only |
| `missing_manufacturer_evidence` | No declaration / extraction |

## Workflow

1. Attach / paste datasheet text → `POST /components/{id}/datasheets/extract-text` (ADMIN/ANALYST/REVIEWER)  
2. Ingest structured materials → `POST /components/{id}/declarations`  
3. Reviewer records review history — **never** auto-promote to verified  
4. Check `GET /components/{id}/evidence-quality` and `GET /components/{id}/manufacturer-coverage`  

## Assistant

- `get_manufacturer_coverage`  
- `get_evidence_quality`  
- `explain_datasheet_extraction`  

Answers must distinguish verified vs estimated quantities and cite evidence.
