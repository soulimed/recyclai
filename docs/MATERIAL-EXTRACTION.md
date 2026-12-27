# Material Extraction — Phase 2

## Scope

Extract material rows from structured declarations and map them to the Phase 1B knowledge base. Electrical datasheet specs are **not** treated as composition.

## Priority of sources

1. Official manufacturer material declarations
2. IPC-1752A declarations
3. Manufacturer substance declarations
4. Verified datasets (including labelled synthetic fixtures)
5. Documented estimates (evidence type `ESTIMATED_COMPONENT_FAMILY`)

## Supported structured inputs

- JSON object/list (`materials` array)
- CSV
- Excel (`.xlsx`)
- XML: not implemented yet (unsupported capability — see EXTERNAL-PROVIDERS)

PDF OCR material extraction reuses Phase 1A upload/extraction for text capture; composition rows still require structured declaration ingest or explicit API payload.

## Mapping rules

For each row:

1. Resolve name via `MaterialKnowledgeInterface.lookup` (name → symbol → aliases)
2. On unique high-confidence match → store `material_id` + CRM/SRM/precious via KB
3. On ambiguous or zero matches → keep `original_material_name`, set `unresolved=true`
4. Never force an incorrect mapping

## Evidence levels on composition rows

| Evidence type | Typical claim level |
|---|---|
| OFFICIAL_MANUFACTURER_DECLARATION / IPC_1752A / VERIFIED_DATASET | VERIFIED |
| MANUFACTURER_DATASHEET | PARTIALLY_VERIFIED |
| ESTIMATED_COMPONENT_FAMILY / others | ESTIMATED |
| No KB match | UNRESOLVED |
