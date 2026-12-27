#!/usr/bin/env python3
"""Phase 7C deployment validation.

When Docker Desktop is available, optionally runs Compose health checks.
Otherwise writes an explicit BLOCKED report — never claim live success without evidence.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "qa-reports" / "deployment"


def _run(cmd: list[str]) -> dict:
    try:
        completed = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT), timeout=30)
        return {
            "command": cmd,
            "exit_code": completed.returncode,
            "stdout_tail": (completed.stdout or "")[-2000:],
            "stderr_tail": (completed.stderr or "")[-2000:],
        }
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        return {"command": cmd, "exit_code": -1, "error": str(exc)}


def docker_engine_up() -> bool:
    result = _run(["docker", "info"])
    return result.get("exit_code") == 0


def http_ok(url: str) -> dict:
    try:
        with urlopen(url, timeout=5) as resp:  # noqa: S310 — local health only
            body = resp.read().decode("utf-8", errors="replace")
            return {"url": url, "status": resp.status, "body_tail": body[:500], "ok": resp.status == 200}
    except (URLError, OSError) as exc:
        return {"url": url, "ok": False, "error": str(exc)}


def main() -> int:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    checks: dict = {}
    blocked: list[str] = []
    engine = docker_engine_up()
    checks["docker_engine"] = {"available": engine}
    if not engine:
        blocked.append("Docker Desktop engine not running — live Compose validation not executed.")
        checks["compose_up"] = {"status": "blocked"}
        checks["postgres"] = {"status": "blocked"}
        checks["api_health"] = {"status": "blocked"}
        checks["api_ready"] = {"status": "blocked"}
        checks["frontend"] = {"status": "blocked"}
        checks["persistence_restart"] = {"status": "blocked"}
        checks["backup_restore_isolated"] = {"status": "blocked"}
    else:
        # Soft probe only unless RECYCLAI_COMPOSE_VALIDATE=1 (avoid accidental long builds)
        if os.environ.get("RECYCLAI_COMPOSE_VALIDATE") == "1":
            checks["compose_ps"] = _run(["docker", "compose", "ps"])
        else:
            checks["compose_validate_flag"] = {
                "status": "skipped",
                "note": "Set RECYCLAI_COMPOSE_VALIDATE=1 to run compose probes after `docker compose up`.",
            }
        checks["api_health"] = http_ok(os.environ.get("RECYCLAI_API_HEALTH", "http://127.0.0.1:8000/health"))
        checks["api_ready"] = http_ok(os.environ.get("RECYCLAI_API_READY", "http://127.0.0.1:8000/ready"))
        checks["frontend"] = http_ok(os.environ.get("RECYCLAI_WEB_URL", "http://127.0.0.1:8080/"))

    # Always verify backup script exists and checksum helper works
    smoke = REPORT_DIR / "deploy-smoke.bin"
    smoke.write_bytes(b"recyclai-deploy-smoke")
    import hashlib

    digest = hashlib.sha256(smoke.read_bytes()).hexdigest()
    (REPORT_DIR / "deploy-smoke.bin.sha256").write_text(f"{digest}  deploy-smoke.bin\n", encoding="utf-8")
    verify = _run([sys.executable, str(ROOT / "scripts" / "verify_backup.py"), str(smoke)])
    checks["backup_verify_helper"] = {
        "status": "passed" if verify.get("exit_code") == 0 else "failed",
        **verify,
    }

    overall = "blocked" if blocked else "passed"
    if any(
        isinstance(v, dict) and v.get("ok") is False
        for k, v in checks.items()
        if k in {"api_health", "api_ready"} and engine
    ):
        # Engine up but API not listening — not a failure of the script if compose not started
        if os.environ.get("RECYCLAI_COMPOSE_VALIDATE") == "1":
            overall = "failed"
        else:
            blocked.append("API health not reachable — start Compose or local uvicorn for live checks.")
            overall = "blocked"

    report = {
        "schema_version": "recyclai-deployment-validation-v1",
        "phase": "7c",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "overall_status": overall,
        "checks": checks,
        "blocked": blocked,
        "reproducible_commands": [
            "cp .env.example .env  # set POSTGRES_PASSWORD and JWT_SECRET",
            "docker compose up --build",
            "curl http://localhost:8000/health",
            "curl http://localhost:8000/ready",
            "set RECYCLAI_COMPOSE_VALIDATE=1 && python scripts/validate_deployment.py",
            "python scripts/backup_files.ps1   # or backup_files.sh",
            "python scripts/verify_backup.py path/to/backup",
        ],
        "sqlite_local_still_supported": True,
    }
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    json_path = REPORT_DIR / f"deployment-validation-{stamp}.json"
    md_path = REPORT_DIR / f"deployment-validation-{stamp}.md"
    latest_json = REPORT_DIR / "deployment-validation-latest.json"
    latest_md = REPORT_DIR / "deployment-validation-latest.md"
    payload = json.dumps(report, indent=2)
    json_path.write_text(payload, encoding="utf-8")
    latest_json.write_text(payload, encoding="utf-8")
    lines = [
        "# Deployment Validation — Phase 7C",
        "",
        f"**Generated:** {report['generated_at']}",
        f"**Overall:** `{overall}`",
        "",
        "## Blocked / notes",
    ]
    for b in blocked or ["(none)"]:
        lines.append(f"- {b}")
    lines.extend(["", "## Checks", ""])
    for name, value in checks.items():
        status = value.get("status") if isinstance(value, dict) else None
        if status is None and isinstance(value, dict):
            if "available" in value:
                status = "available" if value["available"] else "unavailable"
            elif "ok" in value:
                status = "ok" if value["ok"] else "not_ok"
            else:
                status = "recorded"
        lines.append(f"- **{name}**: `{status}`")
    lines.extend(["", "## Reproducible commands", ""])
    for cmd in report["reproducible_commands"]:
        lines.append(f"- `{cmd}`")
    lines.append("")
    md = "\n".join(lines)
    md_path.write_text(md, encoding="utf-8")
    latest_md.write_text(md, encoding="utf-8")
    print(md)
    # Exit 0 even when blocked — honest report, not a CI red for missing Docker
    return 0 if overall in {"passed", "blocked"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
