# RECYCLAI

**PDS-007** — AI-powered critical materials identification and recovery platform for electronic waste (WEEE/DEEE).

Academic year: 2026–2027  
Project title: *Agent IA d’identification des matières critiques/rares dans les déchets électroniques (DEEE).*

## Status

**Phase 8J — Dataset remediation & training readiness** (complete; **no new training until approved**).  
Phases 0–8J are in the repo. Live demo hosted on Render. Next: Phase 9 training (approval required).

| Doc | Use |
|---|---|
| [PROJECT-STATUS.md](PROJECT-STATUS.md) | Phase checklist & metrics |
| [docs/COLLABORATOR-GUIDE.md](docs/COLLABORATOR-GUIDE.md) | Onboarding, architecture, try locally |
| [docs/HOSTING.md](docs/HOSTING.md) | Public URLs + Render auto-deploy from `main` |
| [qa-reports/phase8j/TRAINING-READINESS-REPORT.md](qa-reports/phase8j/TRAINING-READINESS-REPORT.md) | Why training is paused |

**GitHub:** https://github.com/soulimed/recyclai

## Live demo (hosted)

| What | URL |
|---|---|
| **App (UI)** | https://recyclai-web.onrender.com |
| **API** | https://recyclai.onrender.com |
| API health | https://recyclai.onrender.com/health |

On `/login`, choose **First-time bootstrap** to create the first admin.  
Free Render instances sleep after idle time — first load can take ~30–50s.

## What this app does

RECYCLAI helps a team look at electronic waste and say which critical or rare materials are likely in it. You can upload a bill of materials or a board photo, match parts to manufacturers, estimate material mass from evidence, and export a report. The assistant only answers from stored evidence. It does not invent compositions.

## Redeploy / recreate hosting

**[Deploy RECYCLAI on Render](https://render.com/deploy?repo=https://github.com/soulimed/recyclai)** (Blueprint)

Services already live: `recyclai` (API, Docker, root `backend`) and `recyclai-web` (UI, Docker, root `frontend`).  
Set `CORS_ORIGINS=https://recyclai-web.onrender.com` on the API and `VITE_API_BASE_URL=https://recyclai.onrender.com` on the web service.

## Install and set up

### Docker (full app)

```bash
git clone https://github.com/soulimed/recyclai.git
cd recyclai
cp .env.example .env
```

Edit `.env` and replace `CHANGE_ME_DB_PASSWORD` and `CHANGE_ME_LONG_RANDOM_SECRET`. Then:

```bash
docker compose up --build
```

- Web app: http://localhost:8080
- API: http://localhost:8000/docs
- Health: http://localhost:8000/health

### Without Docker

Backend (from `backend/`): create a virtualenv, `pip install -r requirements.txt`, then `uvicorn app.main:app --reload --port 8000`.  
Frontend (from `frontend/`): `npm install` then `npm run dev` (http://localhost:5173).

Details: [Quick start](#quick-start) below, [docs/DEPLOYMENT-GUIDE.md](docs/DEPLOYMENT-GUIDE.md), and [BLUEPRINT.md](BLUEPRINT.md).

## Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11+, FastAPI, Pydantic, SQLAlchemy, Alembic |
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Database | PostgreSQL 16 |
| Infra | Docker Compose, GitHub Actions |

## Quick start

### Prerequisites

- Docker Desktop (recommended), or Python 3.11+ and Node.js 20+
- Git

### With Docker Compose (shared profile)

```bash
cp .env.example .env
# Set POSTGRES_PASSWORD and JWT_SECRET (required)
docker compose up --build
```

- API: http://localhost:8000/health · readiness: `/ready`  
- API docs: http://localhost:8000/docs  
- Web (nginx): http://localhost:8080  
- First user: UI `/login` → **First-time bootstrap** (creates ADMIN)

### Local development

**Backend**

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend**

```bash
cd frontend
npm install
npm run dev
```

**Tests / Phase 7A QA**

```bash
# Unified local QA (backend tests + alembic chain + frontend build/lint → qa-reports/)
python scripts/run_qa.py

# Backend only
cd backend
pytest
```

**Import CRM/SRM reference data**

```bash
cd backend
python scripts/import_materials.py
# or POST /api/v1/materials/import
```

**Identify a component (after API is up)**

```bash
curl -X POST http://localhost:8000/api/v1/components/identify \
  -H "Content-Type: application/json" \
  -d "{\"manufacturer\":\"TI\",\"part_number\":\"LM7805CT\"}"
```

UI: http://localhost:5173/components

**BOM analysis**

```bash
curl -X POST http://localhost:8000/api/v1/bom/import \
  -F "file=@board.csv" \
  -F "board_name=Demo board" \
  -F "auto_analyze=true"
```

UI: http://localhost:5173/bom

**PCB vision (demo without weights)**

```bash
curl -X POST http://localhost:8000/api/v1/vision/analyze \
  -F "file=@board.png"
```

Optional: `pip install ultralytics paddleocr` and set `VISION_YOLO_WEIGHTS` to a **local** PCB-trained `.pt`.  
Training is explicit only: `python scripts/vision_train.py --data ../data/vision/dataset.yaml`

UI: http://localhost:5173/vision  

After association/review: **Generate Visual BOM** → `/vision/bom/{id}` → transfer confirmed lines to Phase 3.

## Repository layout

```text
backend/     FastAPI modular monolith (modules A–J stubs)
frontend/    React dashboard shell (11 placeholder pages)
docs/        Architecture, API, database, AI methodology
.github/     Issue/PR templates and CI
```

## Team workflow

- `main` — stable  
- `develop` — integration  
- `feature/*` — features  
- `fix/*` — bug fixes  

Pull requests required before merging to `main`. CI runs tests on PRs.

## Documentation

- [ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [API.md](docs/API.md)
- [DATABASE.md](docs/DATABASE.md)
- [DEPLOYMENT-GUIDE.md](docs/DEPLOYMENT-GUIDE.md)
- [DOCKER-GUIDE.md](docs/DOCKER-GUIDE.md)
- [AUTHENTICATION-GUIDE.md](docs/AUTHENTICATION-GUIDE.md)
- [ACCESS-CONTROL.md](docs/ACCESS-CONTROL.md)
- [DATABASE-BACKUP-RESTORE.md](docs/DATABASE-BACKUP-RESTORE.md)
- [OPERATIONS-GUIDE.md](docs/OPERATIONS-GUIDE.md)
- [PHASE-7C-VALIDATION.md](docs/PHASE-7C-VALIDATION.md)
- [VISION-EVALUATION.md](docs/VISION-EVALUATION.md)
- [MATERIAL-ESTIMATION-VALIDATION.md](docs/MATERIAL-ESTIMATION-VALIDATION.md)
- [DEPLOYMENT-VALIDATION.md](docs/DEPLOYMENT-VALIDATION.md)
- [PERFORMANCE-BASELINE.md](docs/PERFORMANCE-BASELINE.md)
- [SECURITY-REVIEW.md](docs/SECURITY-REVIEW.md)
- [QA-STRATEGY.md](docs/QA-STRATEGY.md)
- [KNOWN-LIMITATIONS.md](docs/KNOWN-LIMITATIONS.md)
- [CONTRIBUTING.md](CONTRIBUTING.md)

## Security

- Never commit `.env`, API keys, or private datasets  
- Use `.env.example` as the template  
- Do not silently download large AI models in Phase 0  

## License

Academic project — team use under PDS-007 terms.
