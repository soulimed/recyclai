# Multi-User Validation — Phase 7D

**Generated:** 2026-12-18  
**Overall:** `passed` (SQLite sequential smoke)

## What ran

```bash
python scripts/phase7d_multi_user_report.py
# → pytest backend/tests/qa/test_multi_user_validation.py
```

| Result | Value |
|---|---|
| pytest | 4 passed, 0 failed |
| Users exercised | 3 (separate projects) |
| Analyses created | 3 |
| Elapsed (sequential upload/report path) | ~0.08 s |
| Cross-user report access | denied (403) |
| Viewer write attempts | denied (403) |
| Disabled user | denied (403) |

## Scenarios covered

- Multiple users with different roles  
- Separate projects / isolation  
- Sequential uploads and report generation  
- Cross-user data leak checks (API 403)  
- Disabled account cannot authenticate for protected work  

## Not claimed

- Production concurrent scalability  
- Postgres connection-pool behaviour under load  
- Race-condition certification under parallel HTTP (SQLite tests are sequential)

When Docker/Postgres is available, re-run multi-user journeys against Compose and record HTTP timings separately — do not extrapolate from this smoke.

Machine-readable: `qa-reports/phase7d/multi-user-latest.json`
