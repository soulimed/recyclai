# Reporting Guide — Phase 6A

## Purpose

Transform existing BOM analyses, Visual BOMs, and material estimation runs into downloadable professional reports without changing source data.

## Report types

| Type | Required input | Optional |
|---|---|---|
| `bom_analysis` | `bom_analysis_id` | — |
| `visual_pcb` | `visual_bom_id` or `pcb_analysis_id` | — |
| `material_inventory` | `estimation_run_id` | — |
| `comprehensive` | At least one of the above | Combines available sections |

Missing sections are marked unavailable — never invented.

## Formats

- **JSON preview** — `recyclai-report-v1` payload
- **XLSX** — eight worksheets (see EXCEL-EXPORT-GUIDE)
- **PDF** — title page + structured sections (see PDF-REPORT-GUIDE)

## Architecture

```text
ReportAssembler  →  recyclai-report-v1 payload
        ↓
   excel_export / pdf_export / json
        ↓
   ReportFileStorage (upload_dir/reports/{id}/)
        ↓
   generated_reports history row
```

## API

Prefix `/api/v1/reports` — preview, generate, list, metadata, download.

## UI

`/reports` — select sources, preview warnings, generate XLSX/PDF, download history.

## Integrity rules

1. Do not overwrite database analysis values.
2. Do not mix verified and estimated masses.
3. Do not treat missing quantities as zero.
4. Same source IDs + `recyclai-report-v1` → equivalent payloads.
