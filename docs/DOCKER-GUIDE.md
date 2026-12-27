# Docker Guide — Phase 7B

## Services

| Service | Image / build | Role |
|---|---|---|
| `db` | `postgres:16-alpine` | PostgreSQL 16 |
| `api` | `backend/Dockerfile` | FastAPI + Alembic on start |
| `web` | `frontend/Dockerfile` (nginx) | Production static SPA |

## Commands

```bash
cp .env.example .env   # set POSTGRES_PASSWORD + JWT_SECRET
docker compose up --build
docker compose down
```

Optional Vite-in-Docker: `frontend/Dockerfile.dev` (not used by default compose).

## Secrets

- Compose reads `.env` — **never** commit real secrets.
- Dockerfiles contain **no** passwords or JWT secrets.
- `JWT_SECRET` and `POSTGRES_PASSWORD` are required substitutions for shared runs.

## Storage volumes

- `recyclai_pgdata` → Postgres data directory
- `recyclai_uploads` → `/data/uploads` (documents, reports under `reports/`)
- `recyclai_vision` → `/data/vision`

## Healthchecks

- `db`: `pg_isready`
- `api`: HTTP `/health`
- `web` depends on healthy `api`
