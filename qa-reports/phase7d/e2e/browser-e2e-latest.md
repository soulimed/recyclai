# Browser E2E Results — Phase 7D

**Generated:** 2026-12-18T19:56:21.559490+00:00
**Overall:** `blocked`

## Blocked / notes
- @playwright/test not listed in frontend package.json — install with npm i -D @playwright/test
- RECYCLAI_E2E!=1 — live browser suite not executed (by design for default QA).

## How to run

- `cd frontend && npm i -D @playwright/test && npx playwright install chromium`
- `Start API (uvicorn) and frontend (npm run dev or preview)`
- `set RECYCLAI_E2E=1 && set RECYCLAI_WEB_URL=http://127.0.0.1:5173`
- `python scripts/phase7d_browser_e2e.py`
