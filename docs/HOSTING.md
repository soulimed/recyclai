# Hosting RECYCLAI from GitHub

**Source of truth:** https://github.com/soulimed/recyclai  

Goal: collaborators push to GitHub → `main` updates → Render redeploys the same public URLs.

## Live URLs (current)

| Service | Role | URL |
|---|---|---|
| `recyclai-web` | Frontend (nginx) — open this in a browser | https://recyclai-web.onrender.com |
| `recyclai` | FastAPI backend | https://recyclai.onrender.com |
| — | Health | https://recyclai.onrender.com/health |

First-time admin: open the web app → `/login` → **First-time bootstrap**.

Free instances sleep when idle; cold start can take ~30–50 seconds.

## Required env (Render dashboard)

**API (`recyclai`):**

```
CORS_ORIGINS=https://recyclai-web.onrender.com
DATABASE_URL=sqlite:////tmp/recyclai.db
JWT_SECRET=<long-random-secret>
ENVIRONMENT=development
```

**Web (`recyclai-web`):**

```
VITE_API_BASE_URL=https://recyclai.onrender.com
```

(Build-time ARG in `frontend/Dockerfile` defaults to the API URL above.)

## How it was deployed

1. **API:** New Web Service → repo `soulimed/recyclai` → Docker → Root Directory `backend` → Free  
2. **Web:** New Web Service → same repo → Docker → Root Directory `frontend` → Free  
3. Auto-deploy on push to `main` (enable in each service’s settings)

Blueprint alternative: [Deploy on Render](https://render.com/deploy?repo=https://github.com/soulimed/recyclai) using [`render.yaml`](../render.yaml).

## Collaborator workflow

```text
clone → branch → change → commit → push → PR → merge to main
                                              ↓
                                    Render auto-deploy
```

Do **not** commit: `.env`, `*.pt`, raw `data/vision/train|val|test`, upload artifacts.

PCB YOLO weights are **not** in Git. Without weights the API stays in demo mode (safe).
