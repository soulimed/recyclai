# Report Schema — `recyclai-report-v1`

Stable JSON payload used for preview, XLSX, PDF, and history snapshots.

## Top level

| Field | Description |
|---|---|
| `schema_version` | Always `recyclai-report-v1` |
| `report_type` | `bom_analysis` \| `visual_pcb` \| `material_inventory` \| `comprehensive` |
| `title` | Human title |
| `generated_at` | UTC ISO timestamp |
| `source_ids` | `bom_analysis_id`, `visual_bom_id`, `pcb_analysis_id`, `estimation_run_id` |
| `executive_summary` | Key indicators (availability, counts, coverage) |
| `sections` | Named sections (see below) |
| `warnings` | Incomplete / missing data notices |
| `methodology` | Fixed methodology + limitations block |
| `reproducibility` | Note that same source IDs + schema yield equivalent payloads |

## Section envelope

Every section is:

```json
{ "available": true|false, "reason": null|"…", "data": { } | null }
```

Unavailable sections are **not fabricated**.

## Sections

- `bom` — inventory, validation warnings, Phase 3 payload when present
- `visual_pcb` — detections, OCR, reviews, Visual BOM lines, artifact paths
- `material_inventory` — Phase 5 results with separate verified/declared/estimated grams
- `coverage_and_limitations`
- `evidence_and_sources`

## Rules

- Missing mass ≠ zero
- Estimated and verified values never merged into one unlabeled total
- PDF/XLSX renderers consume this schema only (no parallel invented metrics)
