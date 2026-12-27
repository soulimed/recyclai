# Material Evidence Quality — Phase 8B

## Purpose

Separate manufacturer-backed declarations from estimates and unresolved rows — without changing CRM/SRM regulatory logic.

## Buckets

| Bucket | Meaning |
|---|---|
| `verified_declaration` | Verified status + verified confidence |
| `manufacturer_backed_pending_or_mapped` | Official / IPC / verified-dataset evidence type |
| `estimate` | Estimation path / estimated confidence |
| `extracted_unverified` | Present but not verified |
| `unresolved_missing` | Unresolved mapping |

Estimates are **never** auto-promoted to verified declarations.

## API

```http
GET /api/v1/components/{id}/evidence-quality
```

Includes materials, declarations (with source location in raw payload), datasheets, evidence rows, and **review history**.

## Ingest

`POST /components/{id}/declarations` still maps rows through the Material Knowledge Interface.  
Payload metadata now records `synthetic_fixture` and `source_location`.

## Assistant

Tools:

- `get_evidence_quality`
- `explain_datasheet_extraction`
- `explain_pcb_detection_uncertainty`

All cite stored evidence and state uncertainty explicitly.
