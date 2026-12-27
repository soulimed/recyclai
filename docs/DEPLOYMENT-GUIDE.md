# Deployment Guide — Phase 7B

## Profiles

| Profile | Database | Auth | How to run |
|---|---|---|---|
| **Local development** | SQLite or optional local Postgres | Required (bootstrap/login) | `uvicorn` + `npm run dev` — **no Docker required** |
| **Shared deployment** | PostgreSQL (Compose) | Required (`JWT_SECRET`) | `docker compose up --build` |

## Local development (Windows)

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
# optional SQLite:
set DATABASE_URL=sqlite:///./data/recyclai.db
uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend
npm install
npm run dev
```

First API user (when no login-capable users exist):

```bash
POST /api/v1/auth/bootstrap
{ "email": "you@example.com", "password": "ChooseALong1!", "full_name": "Admin" }
```

Or use the UI **First-time bootstrap** on `/login`.

## Shared deployment

1. Copy `.env.example` → `.env` and set **real** `POSTGRES_PASSWORD` and `JWT_SECRET`.
2. `docker compose up --build`
3. Open http://localhost:8080 (nginx frontend) and http://localhost:8000/docs
4. Bootstrap the first ADMIN via `/login` or API.

Volumes persist Postgres data (`recyclai_pgdata`), uploads (`recyclai_uploads`), and vision artifacts (`recyclai_vision`).

## Health

- Liveness: `GET /health`, `GET /api/v1/health`
- Readiness (DB): `GET /ready`, `GET /api/v1/ready`
