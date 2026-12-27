# BOM Analysis — Phase 3

## Purpose

Turn a Bill of Materials (CSV/XLSX) into a board-level inventory of components, identification status, material composition (via Phase 2), and CRM/SRM classifications (via Phase 1B).

## Pipeline

1. **Import** — read file, detect/map columns, validate rows (invalid rows retained with errors)
2. **Create lines** — persist `BOMLine` rows under a `BOMAnalysis` / `Board`
3. **Analyze** — Phase 2 `ComponentIdentificationService` per unique manufacturer+part (cached)
4. **Aggregate** — quantity × absolute material mass; fractions without mass → presence/unknown
5. **Summary / report payload** — stable JSON for future Excel (`recyclai-bom-report-v1`)

Partial completion is first-class: unidentified lines do not fail the whole analysis.

## Statuses

| BOM analysis | Meaning |
|---|---|
| `imported` | File loaded + validated |
| `analyzing` | Resolution in progress |
| `completed` | All valid lines resolved cleanly |
| `partial` | Useful results with unresolved/invalid rows |
| `needs_review` | Ambiguous matches dominate |

| Line identification | Meaning |
|---|---|
| `IDENTIFIED` | Component + materials linked |
| `PARTIALLY_IDENTIFIED` | Component linked, no materials |
| `AMBIGUOUS` | Multiple candidates |
| `NOT_FOUND` | No match (nothing invented) |
| `INVALID` | Failed validation |

## API / UI

- API prefix: `/api/v1/bom`
- UI: `/bom` (upload → mapping → validation → progress → results)

## Traceability

`BOM Analysis → BOM Line → ElectronicComponent → ComponentMaterial → Material → Evidence`
