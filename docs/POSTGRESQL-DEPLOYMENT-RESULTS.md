# PostgreSQL / Docker Deployment Results — Phase 8A

**Generated:** 2026-12-18  
**Overall:** `passed`

## Execution summary

Docker Desktop was started; Compose images built; stack brought up.

| Check | Status |
|---|---|
| docker_info / engine | passed |
| compose_build | passed |
| compose_up (`db`, `api`, `web`) | passed |
| postgres_ready | passed |
| alembic_upgrade_head (live) | **passed** — head `0011_phase7b` (full chain 0001→0011) |
| api_health / api_ready | passed |
| web_reachable (:8080) | passed |
| bootstrap_admin | passed |
| login_logout / refresh revocation | passed |
| role_permissions | passed |
| isolation | passed |
| upload / BOM workflow | passed |
| report_generation | passed |
| estimation + assistant | passed |
| container_restart_persistence | passed |
| frontend_backend_communication | passed |

## Migration note

Entrypoint runs `alembic upgrade head` on API start against Compose Postgres. Verified with:

```bash
docker compose exec -T api python -m alembic current
# → 0011_phase7b (head)
```

## Machine-readable

`qa-reports/phase8a/live-deployment-latest.{json,md}`
