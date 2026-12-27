# Deployment Validation — Phase 7C

**Generated:** 2026-12-18T19:52:28.248444+00:00
**Overall:** `blocked`

## Blocked / notes
- Docker Desktop engine not running — live Compose validation not executed.

## Checks

- **docker_engine**: `unavailable`
- **compose_up**: `blocked`
- **postgres**: `blocked`
- **api_health**: `blocked`
- **api_ready**: `blocked`
- **frontend**: `blocked`
- **persistence_restart**: `blocked`
- **backup_restore_isolated**: `blocked`
- **backup_verify_helper**: `passed`

## Reproducible commands

- `cp .env.example .env  # set POSTGRES_PASSWORD and JWT_SECRET`
- `docker compose up --build`
- `curl http://localhost:8000/health`
- `curl http://localhost:8000/ready`
- `set RECYCLAI_COMPOSE_VALIDATE=1 && python scripts/validate_deployment.py`
- `python scripts/backup_files.ps1   # or backup_files.sh`
- `python scripts/verify_backup.py path/to/backup`
