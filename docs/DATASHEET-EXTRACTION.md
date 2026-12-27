# Datasheet Extraction — Phase 8B

## Capability

Module D (`app.modules.documents`) extracts **candidate fields** from datasheet text (PyMuPDF page text or pasted text).

Prioritized fields:

| Field | Notes |
|---|---|
| Manufacturer | Regex; `extracted_unverified` |
| Part number | Regex; filename stem only as `inferred` fallback |
| Component family | Regex |
| Package | Common JEDEC-style tokens + TO-* |
| Dimensions | Text only — **never** converted to mass |
| Component mass | Only when weight/mass wording is explicit |
| Environmental compliance | RoHS / REACH / halogen-free / IPC-1752 keywords |
| Material declaration text | Free-text section hint; structured ingest still required for KB mapping |

## Evidence classes

- `explicit` — reserved for human-confirmed manufacturer statements
- `extracted_unverified` — regex hit; needs review
- `inferred` — weak hints (e.g. filename)
- `missing` — not found

## API

```http
POST /api/v1/components/{id}/datasheets/extract-text
{ "text": "...", "filename": "optional.pdf", "persist_to_datasheet_id": "optional-uuid" }
```

Persisting writes into `ComponentDatasheet.extracted_metadata` and sets `extraction_status=text_fields_extracted`.

## Hard rules

- Never invent compositions
- Never compute mass from package dimensions
- Extracted fields are **not** verified declarations until review
