# Performance Baseline — Phase 7D

Soft smoke measurements only — **not** a load-test certification.

## How to refresh

```bash
python scripts/run_performance_baseline.py
```

Latest machine-readable: `qa-reports/performance/performance-baseline-latest.json`

## Operations measured

| Name | Description | Soft budget | Example local (2026-12-18, refreshed in 7D) |
|---|---|---|---|
| `bom_insert_300` | Insert 300 BOM lines | < 20 s | ~0.015 s |
| `material_lookup_100` | 100 KB gold lookups | < 8 s | ~0.96 s |
| `xlsx_export_100_lines` | Excel export | < 12 s | ~0.12 s |
| `assistant_10_turns` | 10 assistant messages | < 15 s | ~0.05 s |
| `multi_user_auth_issue_4` | 4 sequential token issues | < 10 s | ~0.005 s |

Phase 7D multi-user sequential upload/report smoke (~3 users): ~0.08 s elapsed — isolation checks only; see [MULTI-USER-VALIDATION.md](MULTI-USER-VALIDATION.md).

Budgets include headroom above typical local timings.

## Bottlenecks / recommendations

- Large BOM inserts: batch `flush`/bulk insert if volumes grow past thousands of lines  
- XLSX: streaming writer if reports exceed memory comfort  
- Assistant: cap history window for very long conversations  
- Avoid premature optimization until baselines show a hot path  

## Concurrent users

SQLite test sessions are not thread-safe; multi-user auth smoke is sequential. Shared Postgres deployment should be re-measured under concurrent HTTP load when Docker Compose is available — do not claim production scalability from these smoke tests.
