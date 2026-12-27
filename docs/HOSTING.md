# Hosting RECYCLAI from GitHub

**Source of truth:** https://github.com/soulimed/recyclai  

Goal: collaborators push to GitHub → `main` updates → optional cloud host redeploys the same URL.

## Recommended path (Render)

1. Create a free account at [render.com](https://render.com) and connect the GitHub account that owns `soulimed/recyclai`.
2. **New → Blueprint** → select `soulimed/recyclai` → use [`render.yaml`](../render.yaml) in the repo root.
3. Set secrets in the Render dashboard (never commit them):
   - `JWT_SECRET` (long random string)
   - `POSTGRES_PASSWORD` (strong password)
4. After first deploy, open the **web** service URL (HTTPS).
5. Visit `/login` → **First-time bootstrap** to create the ADMIN.
6. Enable **Auto-Deploy** on `main` so every push refreshes the live app.

### What you get

| Service | Role |
|---|---|
| `web` | Frontend (nginx) — public URL for humans |
| `api` | FastAPI |
| `db` | Managed Postgres |

PCB YOLO weights are **not** in Git. For real detection on the host, upload `active.pt` via a private disk/secret file or set `VISION_YOLO_WEIGHTS` to a private object-storage URL your team controls. Without weights the API stays in demo mode (safe, zero fabricated boxes).

## Alternatives

- **Railway / Fly.io / Azure Container Apps** — same Docker Compose images; wire “deploy on push to main”.
- **Local only** — `docker compose up --build` (see [COLLABORATOR-GUIDE.md](COLLABORATOR-GUIDE.md)).

## Collaborator workflow (keeps GitHub current)

```text
clone → branch → change → commit → push → PR → merge to main
                                              ↓
                                    (optional) auto-deploy
```

Do **not** commit: `.env`, `*.pt`, raw `data/vision/train|val|test`, upload artifacts.
