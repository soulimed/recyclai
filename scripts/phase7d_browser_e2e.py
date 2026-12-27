#!/usr/bin/env python3
"""Phase 7D Playwright runner — records blocked when deps/browsers/servers unavailable."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
OUT = ROOT / "qa-reports" / "phase7d" / "e2e"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    blocked: list[str] = []
    checks: dict = {}

    npm = "npm.cmd" if os.name == "nt" else "npm"
    npx = "npx.cmd" if os.name == "nt" else "npx"

    # Detect @playwright/test
    pkg = FRONTEND / "package.json"
    has_dep = False
    if pkg.exists():
        text = pkg.read_text(encoding="utf-8")
        has_dep = "@playwright/test" in text
    checks["playwright_in_package_json"] = has_dep
    if not has_dep:
        blocked.append("@playwright/test not listed in frontend package.json — install with npm i -D @playwright/test")

    if os.environ.get("RECYCLAI_E2E") != "1":
        blocked.append("RECYCLAI_E2E!=1 — live browser suite not executed (by design for default QA).")
        overall = "blocked"
    elif blocked:
        overall = "blocked"
    else:
        # Attempt run
        env = os.environ.copy()
        env["RECYCLAI_E2E"] = "1"
        completed = subprocess.run(
            [npx, "playwright", "test", "--reporter=list"],
            cwd=str(FRONTEND),
            capture_output=True,
            text=True,
            env=env,
            timeout=300,
        )
        checks["playwright_exit"] = completed.returncode
        checks["stdout_tail"] = (completed.stdout or "")[-4000:]
        checks["stderr_tail"] = (completed.stderr or "")[-2000:]
        overall = "passed" if completed.returncode == 0 else "failed"
        if completed.returncode != 0:
            blocked.append("Playwright exited non-zero — see stdout/stderr tails.")

    report = {
        "schema_version": "recyclai-browser-e2e-v1",
        "phase": "7d",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "overall_status": overall,
        "checks": checks,
        "blocked": blocked,
        "journeys_specified": [
            "login page render",
            "protected route redirect",
            "API health (request fixture)",
        ],
        "journeys_not_executed_when_blocked": [
            "bootstrap admin",
            "logout",
            "role restrictions",
            "document ingestion",
            "component lookup",
            "BOM analysis",
            "PCB upload",
            "material estimation",
            "report download",
            "assistant conversation",
            "cross-user isolation",
        ],
        "how_to_run": [
            "cd frontend && npm i -D @playwright/test && npx playwright install chromium",
            "Start API (uvicorn) and frontend (npm run dev or preview)",
            "set RECYCLAI_E2E=1 && set RECYCLAI_WEB_URL=http://127.0.0.1:5173",
            "python scripts/phase7d_browser_e2e.py",
        ],
    }
    latest = OUT / "browser-e2e-latest.json"
    md = OUT / "browser-e2e-latest.md"
    latest.write_text(json.dumps(report, indent=2), encoding="utf-8")
    lines = [
        "# Browser E2E Results — Phase 7D",
        "",
        f"**Generated:** {report['generated_at']}",
        f"**Overall:** `{overall}`",
        "",
        "## Blocked / notes",
    ]
    for b in blocked or ["(none)"]:
        lines.append(f"- {b}")
    lines.extend(["", "## How to run", ""])
    for h in report["how_to_run"]:
        lines.append(f"- `{h}`")
    lines.append("")
    md.write_text("\n".join(lines), encoding="utf-8")
    print(md.read_text(encoding="utf-8"))
    return 0 if overall in {"passed", "blocked"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
