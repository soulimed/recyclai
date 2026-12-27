# Contributing to RECYCLAI

## Branching

1. Branch from `develop`: `feature/<short-name>` or `fix/<short-name>`
2. Open a Pull Request into `develop`
3. After integration testing, PR `develop` → `main`

## Commit style

- Prefer clear, imperative messages focused on **why**
- Keep PRs small and reviewable
- Do not commit secrets, models, or private datasets

## Local checks before PR

```bash
cd backend && pytest
cd frontend && npm run build
```

## Code rules

- Business logic lives in `backend/app/modules/`, not in API routes
- Type hints on Python public functions
- Never invent manufacturer data, material %, or datasheets
- Mark estimates vs declared values explicitly

## Reviews

At least one teammate review before merge to `main`.
