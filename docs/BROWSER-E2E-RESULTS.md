# Browser E2E Results — Phase 8A

**Generated:** 2026-12-18  
**Overall:** `passed` — **11 passed**, 0 failed

## Environment

- Stack: Compose `web` on `http://127.0.0.1:8080`, API on `http://127.0.0.1:8000`
- Dependency: `@playwright/test@1.49.1` installed in `frontend/`
- Browser: Chromium (Playwright build)
- Flag: `RECYCLAI_E2E=1`

## Command

```powershell
cd frontend
npm i -D @playwright/test
npx playwright install chromium
$env:RECYCLAI_E2E='1'
$env:RECYCLAI_WEB_URL='http://127.0.0.1:8080'
$env:RECYCLAI_API_URL='http://127.0.0.1:8000'
npx playwright test --workers=1
```

## Suites

| Spec | Result |
|---|---|
| `e2e/critical-journeys.spec.ts` (3) | passed |
| `e2e/phase8a-journeys.spec.ts` (8) | passed |

Covered: health/ready, login page, protected redirect, admin login/logout, role-gated routes, BOM page upload affordance, reports/results, PCB viewer/settings, assistant.

## Artifacts

- JSON: `qa-reports/e2e/playwright-results.json`
- Failures (historical during CORS debug): `qa-reports/e2e/test-results/` (screenshots, traces, video)
- Final run: no failures

## Deployment fix required for E2E

Initial runs failed with UI error `Failed to fetch` because API `CORS_ORIGINS` omitted `http://127.0.0.1:8080`. Fixed in `.env` / `.env.example` and API container recreated.
