# External Providers — Phase 2

## Layout

```text
backend/app/modules/identification/providers/
  base_provider.py
  local_catalog_provider.py      # synthetic fixtures (always available)
  manufacturer_provider.py       # optional HTTP manufacturer APIs
  component_database_provider.py # optional component DBs
  datasheet_provider.py          # optional datasheet retrieval
```

## Configuration (environment)

| Variable | Purpose |
|---|---|
| `MANUFACTURER_API_KEY` / `MANUFACTURER_API_BASE_URL` | Manufacturer search |
| `COMPONENT_DB_API_KEY` | Third-party component database |
| `DATASHEET_API_KEY` | Datasheet retrieval service |

Empty keys → adapters return `disabled` / no candidates. Local identification continues via the DB + synthetic catalog.

## Behavioural rules

- Record provider name, retrieval date, source URL, response status
- Do not invent successful API responses or datasheets
- Respect API rate limits and terms when live adapters are enabled
- Caching hooks are reserved; Phase 2 live HTTP fetch is intentionally not enabled

## Unsupported / limited in Phase 2

- Live manufacturer HTTP adapters (stub only when configured)
- Live Digi-Key / Mouser / Octopart clients
- Automatic PDF material table OCR → structured composition
- XML IPC full schema parser
- Paid datasheet CDN downloads

## Synthetic catalog

`local_synthetic_catalog` ships two labelled fixtures (`LM7805CT`, `STM32F103C8T6`) for demos and tests. Materials attached from this provider use evidence type `VERIFIED_DATASET` with `is_synthetic_fixture=true` — **not** official manufacturer declarations.
