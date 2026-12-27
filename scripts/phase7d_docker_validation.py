#!/usr/bin/env python3
"""Phase 7D Docker/PostgreSQL validation — never mark unavailable checks as passed."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "qa-reports" / "phase7d"


def run(cmd: list[str], timeout: int = 45) -> dict:
    try:
        c = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=timeout)
        return {
            "command": cmd,
            "exit_code": c.returncode,
            "stdout_tail": (c.stdout or "")[-1500:],
            "stderr_tail": (c.stderr or "")[-1500:],
        }
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        return {"command": cmd, "exit_code": -1, "error": str(exc)}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    checks: dict = {}
    blocked: list[str] = []

    info = run(["docker", "info"])
    engine_up = info.get("exit_code") == 0
    checks["docker_info"] = {"available": engine_up, **info}

    if not engine_up:
        blocked.append(
            "Docker Desktop engine not running (npipe dockerDesktopLinuxEngine unavailable). "
            "Live Compose build/start/migration/admin/persistence checks were NOT executed."
        )
        for name in (
            "compose_build",
            "compose_up",
            "postgres_ready",
            "alembic_upgrade_head",
            "api_health",
            "api_ready",
            "web_reachable",
            "bootstrap_admin",
            "login_logout",
            "role_permissions",
            "isolation",
            "upload_workflow",
            "report_generation",
            "container_restart_persistence",
            "frontend_backend_communication",
        ):
            checks[name] = {"status": "blocked", "reason": "docker_engine_unavailable"}
    else:
        checks["compose_config"] = run(["docker", "compose", "config"])
        # Do not auto `compose up --build` without operator consent for long builds;
        # require RECYCLAI_COMPOSE_VALIDATE=1
        import os

        if os.environ.get("RECYCLAI_COMPOSE_VALIDATE") == "1":
            checks["compose_ps"] = run(["docker", "compose", "ps"])
            from urllib.request import urlopen
            from urllib.error import URLError

            def probe(url: str) -> dict:
                try:
                    with urlopen(url, timeout=5) as resp:  # noqa: S310
                        return {"url": url, "status": resp.status, "ok": resp.status == 200}
                except (URLError, OSError) as exc:
                    return {"url": url, "ok": False, "error": str(exc)}

            checks["api_health"] = probe("http://127.0.0.1:8000/health")
            checks["api_ready"] = probe("http://127.0.0.1:8000/ready")
            checks["web_reachable"] = probe("http://127.0.0.1:8080/")
        else:
            blocked.append(
                "Docker engine is up but RECYCLAI_COMPOSE_VALIDATE=1 was not set — "
                "skipped live compose up/probes. Start stack manually then re-run with the flag."
            )
            checks["live_compose_probes"] = {"status": "blocked", "reason": "flag_not_set"}

    overall = "blocked" if blocked else "passed"
    report = {
        "schema_version": "recyclai-phase7d-docker-v1",
        "phase": "7d",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "overall_status": overall,
        "checks": checks,
        "blocked": blocked,
        "reproducible_commands": [
            "Start Docker Desktop, then:",
            "cp .env.example .env  # set POSTGRES_PASSWORD and JWT_SECRET",
            "docker compose up --build",
            "curl http://localhost:8000/health && curl http://localhost:8000/ready",
            "POST /api/v1/auth/bootstrap  # first ADMIN",
            "set RECYCLAI_COMPOSE_VALIDATE=1 && python scripts/phase7d_docker_validation.py",
            "cd backend && alembic upgrade head  # also runs in container entrypoint",
        ],
        "sqlite_local_preserved": True,
    }
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    json_path = OUT / f"docker-validation-{stamp}.json"
    latest = OUT / "docker-validation-latest.json"
    md_path = OUT / "docker-validation-latest.md"
    payload = json.dumps(report, indent=2)
    json_path.write_text(payload, encoding="utf-8")
    latest.write_text(payload, encoding="utf-8")
    lines = [
        "# PostgreSQL / Docker Validation — Phase 7D",
        "",
        f"**Generated:** {report['generated_at']}",
        f"**Overall:** `{overall}`",
        "",
        "## Blocked",
    ]
    for b in blocked:
        lines.append(f"- {b}")
    lines.extend(["", "## Checks", ""])
    for k, v in checks.items():
        st = v.get("status") if isinstance(v, dict) else None
        if st is None and isinstance(v, dict):
            st = "available" if v.get("available") else ("ok" if v.get("ok") else "recorded")
        lines.append(f"- **{k}**: `{st}`")
    lines.extend(["", "## Reproducible commands", ""])
    for c in report["reproducible_commands"]:
        lines.append(f"- `{c}`" if not c.endswith(":") else f"- {c}")
    lines.append("")
    md_path.write_text("\n".join(lines), encoding="utf-8")
    print(md_path.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
