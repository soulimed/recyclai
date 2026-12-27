# API — RECYCLAI

Base URL (local): `http://localhost:8000`  
OpenAPI: `/docs`

## Health

### `GET /health` · `GET /ready`

Liveness and readiness (DB check on `/ready`).

```json
{ "status": "ok", "service": "RECYCLAI", "version": "0.1.0", "environment": "development" }
```

### `GET /api/v1/health` · `GET /api/v1/ready`

Versioned probes for clients / orchestrators.

## Auth (Phase 7B)

Public: `POST /api/v1/auth/bootstrap`, `/login`, `/refresh`, `/logout`.  
Authenticated: `GET /api/v1/auth/me`, `/users` (ADMIN), `POST /users`, `PATCH /users/{id}/active`.

All other application routes require `Authorization: Bearer <access_token>`. See [AUTHENTICATION-GUIDE.md](AUTHENTICATION-GUIDE.md).

### `GET /api/v1/modules`

Returns module registry statuses (`ingestion` 1a, `crm_srm` 1b, `identification`/`composition` 2, `reporting` 3, `vision` 4a).

## Projects (Phase 0 stub)

### `GET /api/v1/projects`

Returns `[]` until project persistence is fully wired.

### `POST /api/v1/projects`

Validates payload; returns a stub `ProjectRead` (not persisted).

## Analyses (Phase 1A)

### `POST /api/v1/analyses`

```json
{ "title": "Board analysis", "input_type": "mixed", "notes": "optional" }
```

Creates an analysis under the default system project. Returns `AnalysisRead` including `file_count`.

### `GET /api/v1/analyses/{analysis_id}`

Returns analysis details and current `file_count`.

### `GET /api/v1/analyses/{analysis_id}/files`

Lists non-deleted uploads for the analysis.

## Uploads (Phase 1A)

### `POST /api/v1/uploads` (multipart)

Form fields:

- `analysis_id` (required UUID)
- `file` (optional file part)
- `component_reference` (optional text; alternative to file)

Supported files: `.pdf`, `.xlsx`, `.csv`, `.png`, `.jpg`, `.jpeg`, `.webp`, `.txt`

Validation: extension allow-list, magic-byte MIME sniffing, max size (`MAX_UPLOAD_SIZE_MB`), non-empty.  
Duplicates (same SHA-256 within analysis) return status `duplicate`.

### `POST /api/v1/uploads/component-reference`

```json
{ "analysis_id": "...", "reference": "STM32F103C8T6" }
```

### `GET /api/v1/uploads?analysis_id=`

List uploads (optional analysis filter).

### `GET /api/v1/uploads/{file_id}`

Upload detail including `extracted_metadata` and ingestion jobs.

### `DELETE /api/v1/uploads/{file_id}`

Soft-deletes DB row (`status=deleted`) and removes the stored file.

## Materials / CRM-SRM (Phase 1B)

### `GET /api/v1/materials?q=&classification=&limit=&offset=`

Paginated material list; optional text query and `CRM|SRM|PRECIOUS` filter.

### `GET /api/v1/materials/search?q=`

Name/symbol/alias search. Returns multiple matches when ambiguous.

### `GET /api/v1/materials/statistics`

Counts for materials, CRM, SRM, precious, aliases, sources, regulatory versions.

### `POST /api/v1/materials/import`

Idempotent import of `data/reference/materials_eu_2024_1252.json`.

### `GET /api/v1/materials/{material_id}`

Detail with aliases, classifications, sources.

### `GET /api/v1/materials/{material_id}/classifications`

### `GET /api/v1/materials/{material_id}/sources`

### `GET /api/v1/classifications/crm|srm|precious`

### `GET /api/v1/regulatory-versions`

## Components (Phase 2)

### `POST /api/v1/components/identify`

```json
{
  "manufacturer": "TI",
  "part_number": "LM7805CT",
  "markings": null,
  "component_category": null,
  "register_if_missing": true,
  "attach_synthetic_materials": true
}
```

Returns `status`, optional `component` detail (materials + evidence), `candidates`, `provider_notes`.

### `POST /api/v1/components/identify/batch`

```json
{ "items": [ { "manufacturer": "TI", "part_number": "LM7805CT" } ] }
```

Summary: totals, identified, needs_review, failed, duplicates, per-item results.

### `GET /api/v1/components?q=&manufacturer=&part_number=&limit=&offset=`

### `GET /api/v1/components/search?q=`

### `GET /api/v1/components/{component_id}`

### `GET /api/v1/components/{component_id}/datasheets`

### `GET /api/v1/components/{component_id}/materials`

### `GET /api/v1/components/{component_id}/evidence`

### `POST /api/v1/components/{component_id}/review`

```json
{ "action": "confirm", "reviewer_notes": "optional", "selected_candidate_id": null }
```

Actions: `confirm` | `reject` | `select_candidate` | `needs_review`.

### `GET /api/v1/components/{component_id}/history`

### `POST /api/v1/components/{component_id}/declarations`

Ingest structured material rows and map via `MaterialKnowledgeInterface`.

## BOM analysis (Phase 3)

### `POST /api/v1/bom/import` (multipart)

Form fields: `file` (`.csv`/`.xlsx`), optional `board_name`, `board_id`, `project_id`, `column_mapping` (JSON string), `auto_analyze` (bool).

Returns analysis detail including `validation_report` and lines.

### `POST /api/v1/bom/{analysis_id}/analyze`

Resolve components (Phase 2), aggregate materials, write summary + report payload.

### `GET /api/v1/bom`

### `GET /api/v1/bom/{analysis_id}`

### `GET /api/v1/bom/{analysis_id}/lines?status=&limit=&offset=`

### `GET /api/v1/bom/{analysis_id}/materials`

### `GET /api/v1/bom/{analysis_id}/summary`

### `GET /api/v1/bom/{analysis_id}/validation`

### `POST /api/v1/bom/{analysis_id}/resolve`

```json
{ "line_id": "...", "action": "select_candidate|mark_not_found", "component_id": null, "notes": null }
```

## Vision (Phase 4A)

### `POST /api/v1/vision/analyze` (multipart)

Upload a PCB image (`.png`/`.jpg`/`.jpeg`/`.webp`). Optional form `analysis_id`.

Returns analysis detail, detections (may be empty in demo mode), disclaimer.

### `POST /api/v1/vision/analyze/from-upload`

```json
{ "source_file_id": "...", "analysis_id": null }
```

Analyze an existing Phase 1A upload.

### `GET /api/v1/vision/analyses`

### `GET /api/v1/vision/analyses/{id}`

### `GET /api/v1/vision/analyses/{id}/detections`

### `GET /api/v1/vision/analyses/{id}/ocr`

### `GET /api/v1/vision/models`

### `GET /api/v1/vision/datasets/statistics`

### `POST /api/v1/vision/datasets/validate`

## Vision integration / Visual BOM (Phase 4B)

### `POST /api/v1/vision/analyses/{id}/associate`

Run Phase 2 matching for all detections.

### `POST /api/v1/vision/detections/{id}/associate`

### `GET /api/v1/vision/detections/{id}/candidates`

### `POST /api/v1/vision/detections/{id}/review`

```json
{ "action": "confirm|reject|mark_unidentified|correct_ocr|retry_identification", "component_id": null, "match_id": null, "corrected_ocr": null, "notes": null }
```

### `GET /api/v1/vision/detections/{id}/reviews`

### `GET /api/v1/vision/detections/{id}/traceability`

### `POST /api/v1/vision/analyses/{id}/visual-bom`

### `GET /api/v1/vision/visual-boms`

### `GET /api/v1/vision/visual-boms/{id}`

### `POST /api/v1/vision/visual-boms/{id}/transfer`

```json
{ "board_name": "Board", "only_confirmed": true, "auto_analyze": true }
```

## Material estimation (Phase 5)

Prefix: `/api/v1/estimation`

### Mass & composition evidence

- `POST /components/{id}/mass` — create/update active component mass evidence
- `GET /components/{id}/mass`
- `POST /components/{id}/composition` — add composition evidence
- `GET /components/{id}/composition`
- `GET /components/{id}/evidence` — combined bundle

### Runs & inventory

- `POST /runs` — `{ "bom_analysis_id"?: uuid, "visual_bom_id"?: uuid }`
- `GET /runs` — optional `bom_analysis_id`
- `GET /runs/{id}`
- `GET /runs/{id}/inventory` — CRM/SRM/precious + unknown partitions
- `GET /runs/{id}/provenance/{result_id}`
- `GET /runs/{id}/report` — `recyclai-material-inventory-v1` payload
- `POST /runs/compare` — `{ "run_a", "run_b" }`

## Reports (Phase 6A)

Prefix: `/api/v1/reports`

### `POST /preview`

```json
{
  "report_type": "bom_analysis|visual_pcb|material_inventory|comprehensive",
  "bom_analysis_id": null,
  "visual_bom_id": null,
  "pcb_analysis_id": null,
  "estimation_run_id": null,
  "title": null
}
```

Returns `recyclai-report-v1` JSON (no file written).

### `POST /generate`

Same body plus `"format": "xlsx|pdf|json"`. Persists history + file under `upload_dir/reports/`.

### `GET /`

List report history (`report_type`, `bom_analysis_id` filters).

### `GET /{id}`

Metadata + payload snapshot.

### `GET /{id}/download`

Attachment download of generated file.

## Assistant (Phase 6B)

Prefix: `/api/v1/assistant`

### `GET /capabilities`

Intents, tools, provider status, suggested questions.

### `GET /context`

Available BOM / Visual BOM / estimation / report IDs.

### `POST /conversations`

Create conversation with optional analysis context.

### `GET /conversations` · `GET /conversations/{id}`

### `PATCH /conversations/{id}/context`

Update selected BOM / estimation / Visual BOM.

### `POST /conversations/{id}/messages`

```json
{ "content": "Which CRM materials are in this run?", "compare_bom_b_id": null }
```

Returns answer, intent, evidence, warnings, provider_meta.

### `GET /conversations/{id}/messages/{message_id}/evidence`

### `POST /compare`

```json
{ "bom_a_id": "…", "bom_b_id": "…" }
```

## Error conventions

- `400` validation errors (extension, MIME, empty, oversized) / bad review action / invalid mass or fraction / bad report request / empty assistant message
- `404` missing analysis/file/material/component/estimation run/report/conversation
- `422` extraction failures after storage attempt

## Phase 7B note

**AUTH-001 resolved.** Only health/ready and auth login/bootstrap/refresh/logout are public. See [SECURITY-REVIEW.md](SECURITY-REVIEW.md) and [ACCESS-CONTROL.md](ACCESS-CONTROL.md).
