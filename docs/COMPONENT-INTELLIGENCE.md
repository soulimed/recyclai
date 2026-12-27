# Component Intelligence — Phase 2

## Purpose

Resolve electronic component identity from manufacturer, part number, markings, or category, then attach datasheets, material declarations, CRM/SRM classifications, and evidence.

## Identification order

1. Local `electronic_components` table
2. Configured manufacturer API adapter (disabled unless keys set)
3. Configured component-database adapter (disabled unless keys set)
4. Datasheet provider adapter (disabled unless keys set)
5. Local **synthetic** catalog (`local_synthetic_catalog`) for demos/tests only
6. Candidate comparison; ambiguous matches → `needs_review`

The engine **never invents** a manufacturer or part number when no source matches.

## Core service

`ComponentIdentificationService` (`backend/app/modules/identification/service.py`):

- `normalize_part_number` / `normalize_manufacturer`
- `search_component` / `identify_component` / `register_component`
- `resolve_manufacturer` / `compare_candidate_matches`
- `request_manual_verification` / `batch_identify`
- `attach_declaration` → composition mapper + `MaterialKnowledgeInterface`

## Batch mode

`POST /api/v1/components/identify/batch` returns per-item status, duplicates, failed references, and a summary. Full BOM workflow is deferred to a later phase.

## Frontend

- `/components` — identify + list
- `/components/:id` — profile (specs, materials, CRM/SRM, evidence, review)

Synthetic fixtures are labelled in API (`is_synthetic_fixture`) and UI.
