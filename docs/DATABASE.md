# Database — RECYCLAI

## Engine

PostgreSQL 16 (Docker Compose service `db`) for production-like runs.

Connection (local default):

```text
postgresql+psycopg2://recyclai:recyclai@localhost:5432/recyclai
```

Override with `DATABASE_URL`. Automated tests use isolated SQLite in-memory databases.

## Migrations

| Revision | Description |
|---|---|
| `0001_phase0` | users, projects, analyses, uploaded_files |
| `0002_phase1a` | upload hashing/status fields, ingestion_jobs, extracted_document_metadata |
| `0003_phase1b` | materials, aliases, classifications, sources, regulatory_versions |
| `0004_phase2` | manufacturers, electronic_components, datasheets, declarations, component_materials, evidence, reviews |
| `0005_phase3` | boards, bom_analyses, bom_lines |
| `0006_phase4a` | pcb_image_analyses, component_detections, ocr_results |
| `0007_phase4b` | vision matches/reviews, visual_boms/lines; detection identification columns |
| `0008_phase5` | mass/composition evidence, estimation runs/results |
| `0009_phase6a` | generated_reports |
| `0010_phase6b` | assistant conversations/messages |
| `0011_phase7b` | password_hash/role, auth_sessions, project_members, ownership columns |

```bash
cd backend
alembic upgrade head
```

## Phase 1A models

- `users`, `projects`, `analyses`
- `uploaded_files` — sha256, detected MIME, file_kind, status, duplicate_of_id, errors
- `ingestion_jobs` — per-upload processing status
- `extracted_document_metadata` — extractor outputs (pages, rows, image size, OCR flag, preview)

## Phase 1B models

- `materials` — canonical_key, name, symbol/formula, atomic_number, manually_verified
- `material_aliases`
- `material_sources`
- `regulatory_versions`
- `material_classifications` — CRM / SRM / PRECIOUS with regulatory version + verification

## Phase 2 models

- `manufacturers` — name + normalized_name
- `electronic_components` — part numbers, family/category, specs JSON, identification_status, synthetic flag
- `component_datasheets` — optional link to `uploaded_files`
- `material_declarations` — declaration type, document reference, raw payload
- `component_materials` — optional FK to Phase 1B `materials`, mass fraction, evidence/confidence, unresolved flag
- `component_evidence` — evidence type, page, provider, text excerpt
- `component_reviews` — manual review audit trail

Reuse: `materials`, `material_sources`, `uploaded_files` — no duplicate material tables.

## Traceability

`Analysis → UploadedFile → IngestionJob / ExtractedDocumentMetadata`

`Material → MaterialClassification → MaterialSource` (+ `RegulatoryVersion`)

`ElectronicComponent → ComponentMaterial → Material` (+ `ComponentEvidence` / `MaterialDeclaration`)

## Phase 3 models

- `boards` — board name/description under `projects`
- `bom_analyses` — status, source_file_id → `uploaded_files`, validation/summary/materials/report JSON snapshots
- `bom_lines` — optional `component_id` → `electronic_components`, quantities, validation + identification status

## Traceability (BOM)

`Board → BOMAnalysis → BOMLine → ElectronicComponent → ComponentMaterial → Material`

## Phase 4A models

- `pcb_image_analyses` — links `uploaded_files` / optional `analyses`, mode, model/dataset version, artifact paths
- `component_detections` — class, bbox JSON, detection confidence, crop path
- `ocr_results` — raw/normalized text, OCR confidence, recognition status

## Traceability (vision)

`UploadedFile → PCBImageAnalysis → ComponentDetection → OCRResult` (+ processed/overlay/crop artifacts on disk)

## Phase 4B models

- `component_detections` extended: identification_status, identification_confidence, selected_component_id, match_source, corrected_ocr_text
- `vision_component_matches` — ranked Phase 2 candidates + evidence JSON
- `vision_reviews` — append-only human decisions (original OCR preserved)
- `visual_boms` / `visual_bom_lines` — board inventory; optional `bom_analysis_id` / `bom_line_id` after Phase 3 transfer

## Traceability (4B)

`Detection → Match/Review → VisualBOMLine → BOMLine → ComponentMaterial → Material`

## Phase 5 models

- `component_mass_evidence` — original/normalized component mass, source, verification, active flag
- `material_composition_evidence` — absolute / fraction / percentage / range / presence / unknown
- `material_estimation_runs` — BOM or Visual BOM input, coverage, summary, report payload
- `material_estimation_results` — per-material inventory with separate verified/declared/estimated grams + provenance

Migration: `0008_phase5`

## Traceability (5)

`BOMLine|VisualBOM → Component → MassEvidence + CompositionEvidence → EstimationResult → Material (CRM/SRM)`

## Phase 6A models

- `generated_reports` — report type/format, source analysis IDs, schema version, status, stored path, payload snapshot, warnings

Migration: `0009_phase6a`

## Traceability (6A)

`BOM|VisualBOM|EstimationRun → recyclai-report-v1 payload → GeneratedReport file (xlsx/pdf/json)`

## Phase 6B models

- `assistant_conversations` — optional project + BOM / Visual BOM / estimation / PCB context
- `assistant_messages` — user/assistant turns with intent, evidence, tool_calls, provider_meta, warnings

Migration: `0010_phase6b`

## Traceability (6B)

`Conversation context → read-only tools → stored evidence refs → AssistantMessage`

## Phase 7A (QA)

Integrity checks assert a **linear** Alembic chain and verify:

- Idempotent material imports
- Estimation / report snapshot reproducibility
- Mass evidence history preservation
- Deleting an estimation run does not cascade-delete unrelated components

## Phase 7B models / migration `0011_phase7b`

- `users.password_hash`, `users.role`
- `project_members` — shared project access
- `auth_sessions` — refresh token hashes + revocation
- `generated_reports.created_by_user_id`
- `assistant_conversations.owner_user_id`

SQLite remains supported for local/tests (`create_all` / optional `sqlite://` URL). Postgres is the shared Compose engine; live `alembic upgrade head` on Postgres is exercised when `RECYCLAI_PG_TEST_URL` is set.
