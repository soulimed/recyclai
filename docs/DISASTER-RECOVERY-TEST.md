# Disaster Recovery Test — Phase 8A

**Generated:** 2026-12-18  
**Overall:** `passed` (isolated PostgreSQL restore)

## Guardrails

- Primary Compose database `recyclai` was **not** overwritten.
- Restore target: isolated database `recyclai_dr_8a`.
- Local SQLite / `data/` development paths were **not** touched.

## Verified

| Item | Result |
|---|---|
| `pg_dump` of primary | passed |
| Create isolated restore DB | passed |
| Restore dump into `recyclai_dr_8a` | passed |
| User/project counts match primary | passed |
| Orphan analyses (FK) = 0 | passed |
| Upload volume present on API | passed |
| Primary user count unchanged after restore | passed |
| `GET /ready` after restore | passed |

## Commands

```powershell
python scripts/phase8a_postgres_disaster_recovery.py
```

Artifacts: `qa-reports/phase8a/postgres-dr/` (dump + checksum + report).

## Limitations

1. File/object restore for uploads is volume-backed (`recyclai_uploads`); this test confirms the volume is mounted, not a full tar restore drill.
2. Operator production RPO/RTO is not certified by this academic sandbox.
3. Earlier Phase 7D SQLite sandbox DR remains valid for offline Windows work.
