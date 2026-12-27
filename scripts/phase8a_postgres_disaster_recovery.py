#!/usr/bin/env python3
"""Phase 8A isolated PostgreSQL backup/restore validation.

Never overwrites the primary Compose database. Creates recyclai_dr_8a,
restores a pg_dump into it, verifies row counts + upload volume files,
and leaves the primary recyclai DB intact.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "qa-reports" / "phase8a" / "postgres-dr"
BACKUP_DIR = OUT / "backups"
RESTORE_DB = "recyclai_dr_8a"
PRIMARY_DB = os.environ.get("POSTGRES_DB", "recyclai")
PG_USER = os.environ.get("POSTGRES_USER", "recyclai")


def run(
    cmd: list[str],
    *,
    timeout: int = 180,
    env: dict | None = None,
    truncate: bool = True,
) -> dict:
    try:
        c = subprocess.run(
            cmd,
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env or os.environ.copy(),
        )
        stdout = c.stdout or ""
        stderr = c.stderr or ""
        return {
            "cmd": cmd,
            "exit_code": c.returncode,
            "stdout": stdout[-4000:] if truncate else stdout,
            "stdout_full": stdout if not truncate else None,
            "stderr": stderr[-4000:] if truncate else stderr,
        }
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        return {"cmd": cmd, "exit_code": -1, "error": str(exc)}


def docker_exec(*args: str, timeout: int = 180, truncate: bool = True) -> dict:
    return run(["docker", "compose", "exec", "-T", *args], timeout=timeout, truncate=truncate)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dump_path = BACKUP_DIR / f"recyclai-{stamp}.sql"
    checks: dict = {}
    failures: list[str] = []

    # Ensure stack is up
    ps = run(["docker", "compose", "ps", "-q", "db"])
    if ps.get("exit_code") != 0 or not (ps.get("stdout") or "").strip():
        report = {
            "overall_status": "blocked",
            "blocked": ["Compose db service not running"],
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
        (OUT / "postgres-dr-latest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print("blocked: db not running")
        return 0

    # Count primary rows (users) before
    before = docker_exec(
        "db",
        "psql",
        "-U",
        PG_USER,
        "-d",
        PRIMARY_DB,
        "-tAc",
        "SELECT count(*) FROM users;",
    )
    checks["primary_users_before"] = {
        "status": "passed" if before.get("exit_code") == 0 else "failed",
        "count": (before.get("stdout") or "").strip(),
    }
    if before.get("exit_code") != 0:
        failures.append("primary_users_before")

    # Logical dump of primary (via docker exec pg_dump → host file). Do not truncate.
    dump = docker_exec(
        "db",
        "pg_dump",
        "-U",
        PG_USER,
        "-d",
        PRIMARY_DB,
        "--no-owner",
        "--format=plain",
        timeout=300,
        truncate=False,
    )
    dump_sql = dump.get("stdout_full") or dump.get("stdout") or ""
    if dump.get("exit_code") != 0 or not dump_sql.strip():
        checks["pg_dump"] = {"status": "failed", "stderr": dump.get("stderr")}
        failures.append("pg_dump")
        overall = "failed"
    else:
        dump_path.write_text(dump_sql, encoding="utf-8")
        digest = hashlib.sha256(dump_path.read_bytes()).hexdigest()
        (dump_path.with_suffix(dump_path.suffix + ".sha256")).write_text(digest + "\n", encoding="utf-8")
        checks["pg_dump"] = {
            "status": "passed",
            "file": str(dump_path.relative_to(ROOT)),
            "sha256": digest,
            "bytes": dump_path.stat().st_size,
        }

        # Drop/create isolated restore DB (never the primary name)
        if RESTORE_DB == PRIMARY_DB:
            raise SystemExit("Refusing to restore into primary database name")
        drop = docker_exec(
            "db",
            "psql",
            "-U",
            PG_USER,
            "-d",
            "postgres",
            "-c",
            f"DROP DATABASE IF EXISTS {RESTORE_DB};",
        )
        create = docker_exec(
            "db",
            "psql",
            "-U",
            PG_USER,
            "-d",
            "postgres",
            "-c",
            f"CREATE DATABASE {RESTORE_DB};",
        )
        checks["create_restore_db"] = {
            "status": "passed" if drop.get("exit_code") == 0 and create.get("exit_code") == 0 else "failed",
            "restore_db": RESTORE_DB,
            "primary_untouched": PRIMARY_DB,
        }
        if checks["create_restore_db"]["status"] != "passed":
            failures.append("create_restore_db")

        # Restore dump into isolated DB via stdin
        restore = run(
            [
                "docker",
                "compose",
                "exec",
                "-T",
                "db",
                "psql",
                "-U",
                PG_USER,
                "-d",
                RESTORE_DB,
            ],
            timeout=300,
        )
        # Need to pipe file — use subprocess with stdin
        try:
            c = subprocess.run(
                ["docker", "compose", "exec", "-T", "db", "psql", "-U", PG_USER, "-d", RESTORE_DB],
                cwd=str(ROOT),
                input=dump_path.read_text(encoding="utf-8"),
                capture_output=True,
                text=True,
                timeout=300,
            )
            restore = {
                "exit_code": c.returncode,
                "stdout": (c.stdout or "")[-2000:],
                "stderr": (c.stderr or "")[-2000:],
            }
        except subprocess.TimeoutExpired as exc:
            restore = {"exit_code": -1, "error": str(exc)}

        checks["restore_isolated"] = {
            "status": "passed" if restore.get("exit_code") == 0 else "failed",
            "exit_code": restore.get("exit_code"),
            "stderr_tail": (restore.get("stderr") or "")[-500:],
        }
        if checks["restore_isolated"]["status"] != "passed":
            failures.append("restore_isolated")

        # Verify restored counts
        users = docker_exec(
            "db",
            "psql",
            "-U",
            PG_USER,
            "-d",
            RESTORE_DB,
            "-tAc",
            "SELECT count(*) FROM users;",
        )
        projects = docker_exec(
            "db",
            "psql",
            "-U",
            PG_USER,
            "-d",
            RESTORE_DB,
            "-tAc",
            "SELECT count(*) FROM projects;",
        )
        # FK sanity: analyses with missing projects
        orphans = docker_exec(
            "db",
            "psql",
            "-U",
            PG_USER,
            "-d",
            RESTORE_DB,
            "-tAc",
            "SELECT count(*) FROM analyses a LEFT JOIN projects p ON a.project_id=p.id WHERE p.id IS NULL;",
        )
        users_n = (users.get("stdout") or "").strip()
        before_n = (before.get("stdout") or "").strip()
        orphan_n = (orphans.get("stdout") or "").strip()
        integrity_ok = (
            users.get("exit_code") == 0
            and users_n == before_n
            and orphan_n == "0"
            and projects.get("exit_code") == 0
        )
        checks["referential_integrity"] = {
            "status": "passed" if integrity_ok else "failed",
            "users_restored": users_n,
            "users_primary": before_n,
            "projects": (projects.get("stdout") or "").strip(),
            "orphan_analyses": orphan_n,
        }
        if not integrity_ok:
            failures.append("referential_integrity")

    # Upload volume files still present (Compose volume)
    files_check = docker_exec("api", "python", "-c", "import os; print(os.path.isdir('/data/uploads'), len(os.listdir('/data/uploads')) if os.path.isdir('/data/uploads') else -1)")
    checks["upload_volume_present"] = {
        "status": "passed" if files_check.get("exit_code") == 0 and "True" in (files_check.get("stdout") or "") else "failed",
        "stdout": (files_check.get("stdout") or "").strip(),
    }
    if checks["upload_volume_present"]["status"] != "passed":
        failures.append("upload_volume_present")

    # Primary still intact after restore
    after = docker_exec(
        "db",
        "psql",
        "-U",
        PG_USER,
        "-d",
        PRIMARY_DB,
        "-tAc",
        "SELECT count(*) FROM users;",
    )
    primary_ok = after.get("exit_code") == 0 and (after.get("stdout") or "").strip() == (
        before.get("stdout") or ""
    ).strip()
    checks["primary_untouched"] = {
        "status": "passed" if primary_ok else "failed",
        "users_before": (before.get("stdout") or "").strip(),
        "users_after": (after.get("stdout") or "").strip(),
        "primary_db": PRIMARY_DB,
        "restore_db": RESTORE_DB,
    }
    if not primary_ok:
        failures.append("primary_untouched")

    # App still ready against primary
    from urllib.request import urlopen

    try:
        with urlopen("http://127.0.0.1:8000/ready", timeout=10) as resp:  # noqa: S310
            ready_ok = resp.status == 200
    except Exception as exc:  # noqa: BLE001
        ready_ok = False
        checks["app_ready_after"] = {"status": "failed", "error": str(exc)}
    else:
        checks["app_ready_after"] = {"status": "passed" if ready_ok else "failed"}
    if not ready_ok:
        failures.append("app_ready_after")

    overall = "failed" if failures else "passed"
    report = {
        "schema_version": "recyclai-phase8a-postgres-dr-v1",
        "phase": "8a",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "overall_status": overall,
        "checks": checks,
        "failures": failures,
        "commands": [
            "docker compose exec -T db pg_dump -U recyclai -d recyclai --no-owner",
            f"CREATE DATABASE {RESTORE_DB};  # never primary",
            f"psql -U recyclai -d {RESTORE_DB} < dump.sql",
        ],
        "limitations": [
            "File volume restore is separate from pg_dump (uploads live on recyclai_uploads volume).",
            "This test restores into an isolated database name only.",
            "Local SQLite development DB under data/ was not touched.",
        ],
    }
    (OUT / f"postgres-dr-{stamp}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (OUT / "postgres-dr-latest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    lines = [
        "# Phase 8A PostgreSQL Disaster Recovery",
        "",
        f"**Generated:** {report['generated_at']}",
        f"**Overall:** `{overall}`",
        "",
        f"- Primary DB: `{PRIMARY_DB}` (untouched)",
        f"- Restore DB: `{RESTORE_DB}` (isolated)",
        "",
        "## Checks",
        "",
    ]
    for name, detail in checks.items():
        lines.append(f"- **{name}**: `{detail.get('status')}`")
    if failures:
        lines.extend(["", "## Failures", ""])
        for f in failures:
            lines.append(f"- {f}")
    lines.extend(["", "## Limitations", ""])
    for lim in report["limitations"]:
        lines.append(f"- {lim}")
    lines.append("")
    md = "\n".join(lines)
    (OUT / "postgres-dr-latest.md").write_text(md, encoding="utf-8")
    print(md)
    return 0 if overall == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
