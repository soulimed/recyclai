# PostgreSQL / Docker Validation — Phase 7D

**Generated:** 2026-12-18T19:56:12.839417+00:00
**Overall:** `blocked`

## Blocked
- Docker Desktop engine not running (npipe dockerDesktopLinuxEngine unavailable). Live Compose build/start/migration/admin/persistence checks were NOT executed.

## Checks

- **docker_info**: `recorded`
- **compose_build**: `blocked`
- **compose_up**: `blocked`
- **postgres_ready**: `blocked`
- **alembic_upgrade_head**: `blocked`
- **api_health**: `blocked`
- **api_ready**: `blocked`
- **web_reachable**: `blocked`
- **bootstrap_admin**: `blocked`
- **login_logout**: `blocked`
- **role_permissions**: `blocked`
- **isolation**: `blocked`
- **upload_workflow**: `blocked`
- **report_generation**: `blocked`
- **container_restart_persistence**: `blocked`
- **frontend_backend_communication**: `blocked`

## Reproducible commands

- Start Docker Desktop, then:
- `cp .env.example .env  # set POSTGRES_PASSWORD and JWT_SECRET`
- `docker compose up --build`
- `curl http://localhost:8000/health && curl http://localhost:8000/ready`
- `POST /api/v1/auth/bootstrap  # first ADMIN`
- `set RECYCLAI_COMPOSE_VALIDATE=1 && python scripts/phase7d_docker_validation.py`
- `cd backend && alembic upgrade head  # also runs in container entrypoint`
