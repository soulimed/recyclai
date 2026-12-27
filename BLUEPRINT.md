# RECYCLAI blueprint

RECYCLAI is one web app and one API. The browser never talks to the database. The API owns identification, vision, materials, reports, and the assistant.

## Shape

```text
Browser (recyclai-web)
    │  HTTPS
    ▼
FastAPI (recyclai-api)
    │
    ├── auth, BOM, components, vision, materials, reports, assistant
    ▼
PostgreSQL (recyclai-db)
```

Locally the same shape is Docker Compose: `web` on port 8080, `api` on port 8000, `db` as Postgres 16. See `docker-compose.yml`.

The cloud shape is the Render blueprint in `render.yaml`:

| Service | What it is | How people reach it |
|---|---|---|
| `recyclai-web` | Built frontend (nginx) | Public site URL after deploy |
| `recyclai-api` | FastAPI container | `/health`, `/ready`, `/docs` |
| `recyclai-db` | Managed Postgres | Private; only the API connects |

Deploy that blueprint here: https://render.com/deploy?repo=https://github.com/soulimed/recyclai

After it finishes, the **recyclai-web** URL on the Render dashboard is the try-it address. Point `VITE_API_BASE_URL` at the API URL and `CORS_ORIGINS` at the web URL, then redeploy web once.

## Modules inside the API

| Piece | Job |
|---|---|
| Ingestion | Accept references, BOM files, and images |
| Identification | Resolve manufacturer and part number |
| BOM | Import, validate, and roll up a board |
| Vision | PCB image analysis and visual BOM (demo mode without weights) |
| Materials | Critical-raw-material knowledge base |
| Estimation | Mass from evidence, not guessed compositions |
| Assistant | Answers grounded in stored evidence |
| Reporting | Excel and PDF export |
| Auth | First admin via bootstrap, then login |

Documents and recycling advice are still stubs. Training weights and private datasets stay out of Git.

## What you need on a machine

- Git
- Docker Desktop, **or** Python 3.11+ and Node.js 20+
- A copy of `.env.example` saved as `.env`, with a real database password and `JWT_SECRET`

```bash
git clone https://github.com/soulimed/recyclai.git
cd recyclai
cp .env.example .env
docker compose up --build
```

Open http://localhost:8080 and create the first admin from **First-time bootstrap** on `/login`.

Without Docker, run the API with `uvicorn app.main:app --reload --port 8000` from `backend/` and `npm run dev` from `frontend/`.

## What is not in the repository

- `.env` and any API keys
- YOLO weights (`*.pt`)
- Raw vision training images
- Uploaded board files

Without weights, vision stays in demo mode and does not invent detections.
