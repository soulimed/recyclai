# QA Strategy — Phase 7A

## Goals

Validate reliability, integrity, scientific arithmetic consistency, security posture (honest), and reproducibility of RECYCLAI Phases 0–6B **without rebuilding modules**.

## Layers

| Layer | Location | Focus |
|---|---|---|
| Unit | `backend/tests/test_*.py` | Module behaviour |
| Scientific fixtures | `backend/tests/qa/fixtures_scientific.py` + `test_scientific_fixtures.py` | Hand-checked arithmetic |
| E2E workflows | `backend/tests/qa/test_e2e_workflows.py` | A–E critical paths |
| Integrity | `backend/tests/qa/test_data_integrity.py` | FK, history, migrations |
| Assistant eval | `backend/tests/qa/test_assistant_evaluation.py` | Intent/evidence metrics |
| Security | `backend/tests/qa/test_security_review.py` | Upload, path, auth gaps |
| Performance smoke | `backend/tests/qa/test_performance_smoke.py` | Soft budgets |
| Frontend static | `backend/tests/qa/test_frontend_routes.py` + `npm run build` | Routes + build |

## Unified command

```bash
python scripts/run_qa.py
```

Outputs: `qa-reports/qa-report-latest.json` and `.md`.

## Classification

- **Passed** — assertion green
- **Failed** — must be fixed or explicitly documented
- **Skipped** — optional tool missing
- **Blocked** — external resource unavailable (e.g. live LLM, YOLO weights)
- **Not yet validated** — listed in QA report (auth production, real PCB accuracy, browser UI)

## Rules

- Do not change calculation methodology only to pass tests.
- Do not replace real validation with silent mocks (fixtures must be labelled).
- Do not claim production security without auth implementation.
