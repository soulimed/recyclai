# Collaborator guide — RECYCLAI (PDS-007)

**Repo:** https://github.com/soulimed/recyclai  
**Live app:** https://recyclai-web.onrender.com  
**API:** https://recyclai.onrender.com (`/health`, `/docs`)  
**Purpose:** Academic platform for AI-assisted identification of critical/rare materials in WEEE/DEEE electronics.

## Where we are (phase map)

| Phase | Topic | Status |
|---|---|---|
| 0–7D | Platform foundation, auth, BOM, materials, reporting, assistant | Done |
| 8A–8B | Deploy / vision dataset tooling | Done |
| 8C–8D | Dataset import + baseline/improved YOLO training (CPU) | Done (weak detector) |
| 8E–8G | Detector investigation, precision profile, reliability | Done |
| 8H | Human identity gate + imgsz-640 inference | Done |
| 8I | Root-cause investigation | Done |
| **8J** | **Dataset remediation & training readiness** | **Done — awaiting training approval** |
| 9+ | New training / production detector | **Not started** |

Authoritative status: [`PROJECT-STATUS.md`](../PROJECT-STATUS.md).  
Vision readiness: [`qa-reports/phase8j/TRAINING-READINESS-REPORT.md`](../qa-reports/phase8j/TRAINING-READINESS-REPORT.md).

## What works today

- Full-stack app: FastAPI + React + Postgres (or SQLite locally)
- Auth (JWT), roles, BOM/materials/reporting flows
- PCB Vision upload → detect → OCR → human review → Visual BOM
- Identity safeguard: OCR never auto-`IDENTIFIED`; BOM/materials need human confirm
- Inference profiles: `precision_v1` (default), `baseline_v1`

## What does **not** work well yet

- PCB detector usable coverage ≈ **5%** (most components missed)
- No production-ready full-board inventory claim
- Raw PCB dataset + `.pt` weights are **not** in Git (size/license) — keep local or private storage
- Shared cloud demo URL requires a host (Render/Railway/Fly) connected to this repo

## Architecture (short)

```
frontend (Vite/React)  →  API /api/v1/* (FastAPI)  →  Postgres
                              ↓
                    vision module (YOLO local weights)
                              ↓
                    human review → Visual BOM → materials (gated)
```

See [`docs/ARCHITECTURE.md`](ARCHITECTURE.md), [`docs/VISION.md`](VISION.md), [`docs/API.md`](API.md).

## Try the app locally

```bash
git clone https://github.com/soulimed/recyclai.git
cd recyclai
cp .env.example .env
# set JWT_SECRET; for Docker also POSTGRES_PASSWORD
```

**Docker (recommended shared preview):**

```bash
docker compose up --build
```

- Web: http://localhost:8080  
- API docs: http://localhost:8000/docs  
- First visit `/login` → **First-time bootstrap** (ADMIN)

**Dev without Docker:**

```bash
# backend
cd backend && python -m venv .venv && .venv\Scripts\activate  # Windows
pip install -r requirements.txt
# optional vision: pip install -r requirements-vision.txt
set DATABASE_URL=sqlite:///../data/recyclai.db
uvicorn app.main:app --reload --port 8000

# frontend
cd frontend && npm install && npm run dev
```

Place PCB weights at `data/vision/weights/active.pt` (not in Git). Without weights the API runs in **demo mode** (zero fabricated detections).

## Keep GitHub always updated

1. Work on a branch: `git checkout -b feature/…`
2. Commit often; never commit `.env`, weights, or raw dataset folders
3. Push: `git push -u origin HEAD`
4. Open a PR into `main` on GitHub
5. Optional: enable **Render / Railway / Fly** “Deploy on push to main” so the live URL tracks `main`

GitHub Actions CI (when enabled) runs tests on PRs — see `.github/workflows/`.

## Blueprint for next training (do not start without approval)

Documented in Phase 8J:

1. Train primarily on **APPROVED** source family (`pcba`); hold incomplete / uncleared sources  
2. Shared preprocess: raw RGB + EXIF (see `data/vision/preprocessing_spec_v1.json`)  
3. Authorized pretrained backbone (not 8C scratch)  
4. Small-object strategy (imgsz ≥ 640, mosaic/multi-scale)  
5. Image-id-aware evaluation only  
6. External never-seen boards before any generalization claim  

## Honest limitations for demos

Say clearly: vision proposes **candidate regions**; humans confirm identity; materials are **never** inferred from pixels alone.
