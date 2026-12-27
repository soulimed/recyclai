# Deployment Validation — Phase 8A

## Status (2026-12-18)

**Live Compose deployment validated** on this machine.

| Criterion | Result |
|---|---|
| Compose services start | **passed** (`db`, `api`, `web` healthy) |
| PostgreSQL migrations to `0011_phase7b` | **passed** |
| Auth / RBAC / isolation in deployment | **passed** |
| Browser Playwright E2E | **passed** (11/11) |
| PostgreSQL backup/restore (isolated DB) | **passed** |
| Local SQLite development | **passed** (pytest still green) |

## How to start

```powershell
# If Docker Desktop is installed but stopped:
Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"
# Wait until: docker info

copy .env.example .env   # set POSTGRES_PASSWORD, JWT_SECRET; expand CORS for 127.0.0.1:8080
docker compose up --build -d
python scripts/phase8a_live_deployment_validation.py
```

## Deployment fixes applied in 8A

1. Added `backend/.dockerignore` and `frontend/.dockerignore` (exclude `.venv` / `node_modules`) so image builds do not EOF on huge contexts.
2. Completed local `.env` Compose keys (`POSTGRES_*`, `JWT_SECRET`) while preserving SQLite `DATABASE_URL` for local/dev.
3. Expanded `CORS_ORIGINS` to include `http://127.0.0.1:8080` (browser E2E was failing with `Failed to fetch` when Origin was `127.0.0.1`).
4. Stopped a local Python process that was binding `127.0.0.1:8000` and shadowing Compose.

## Scripts

| Script | Purpose |
|---|---|
| `scripts/phase8a_live_deployment_validation.py` | Health, migrations, auth, BOM, reports, assistant, restart persistence |
| `scripts/phase8a_postgres_disaster_recovery.py` | Isolated `recyclai_dr_8a` restore — never overwrites primary |
| `scripts/validate_deployment.py` | Legacy 7C probe helper |

Reports: `qa-reports/phase8a/`

## SQLite

Local Windows development with SQLite remains fully supported and is unaffected by Compose volumes.
