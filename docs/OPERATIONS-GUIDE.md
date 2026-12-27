# Operations Guide — Phase 7B

## Startup validation

On API boot:

- Resolves JWT secret (fails outside development if missing/unsafe).
- Ensures `UPLOAD_DIR` configured.
- Structured startup log (no secrets).

## Health probes

| Endpoint | Meaning |
|---|---|
| `/health` | Process alive |
| `/ready` | DB `SELECT 1` succeeds |

Compose uses `/health` for the API container.

## Logging

- Access log includes method, path, status, duration, `X-Correlation-ID`.
- Clients may send `X-Correlation-ID`; otherwise one is generated and returned.
- Do **not** log passwords, tokens, API keys, or file contents (`redact_mapping` helper available).

## Migrations

Container entrypoint runs `alembic upgrade head` unless `RUN_MIGRATIONS=0`.

Local:

```bash
cd backend
alembic upgrade head
```

## Monitoring checklist

1. `/ready` green
2. Disk free on upload/vision volumes
3. Backup checksum jobs succeed
4. Auth bootstrap used once; no shared default passwords
