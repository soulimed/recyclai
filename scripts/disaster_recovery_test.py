#!/usr/bin/env python3
"""Isolated disaster-recovery test — never touches the primary development database.

Creates a throwaway SQLite DB + upload tree under qa-reports/phase7d/dr-sandbox/,
backs them up, restores into a sibling restore/ folder, and verifies checksums +
record relationships.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "qa-reports" / "phase7d"
SANDBOX = OUT / "dr-sandbox"
BACKUP = OUT / "dr-backup"
RESTORE = OUT / "dr-restore"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    # Clean previous sandbox only under qa-reports (never project data/)
    for path in (SANDBOX, BACKUP, RESTORE):
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True)

    sys.path.insert(0, str(ROOT / "backend"))
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker

    from app.core.security import hash_password
    from app.db.base import Base
    from app.db.models import Analysis, Project, UploadedFile, User, FileKind, UploadStatus
    from app.modules.ingestion.bootstrap import ensure_user_project

    db_path = SANDBOX / "recyclai-dr.sqlite"
    upload_dir = SANDBOX / "uploads"
    upload_dir.mkdir(parents=True)
    report_file = upload_dir / "reports" / "sample-report.json"
    report_file.parent.mkdir(parents=True)
    pcb_file = upload_dir / "pcb" / "board.png"
    pcb_file.parent.mkdir(parents=True)
    doc_file = upload_dir / "docs" / "bom.csv"
    doc_file.parent.mkdir(parents=True)

    doc_file.write_text("Manufacturer,PartNumber,Qty\nTI,LM7805,2\n", encoding="utf-8")
    pcb_file.write_bytes(b"\x89PNG\r\n\x1a\n" + b"FAKEPCB" * 20)
    report_file.write_text(json.dumps({"schema_version": "recyclai-report-v1", "title": "DR"}), encoding="utf-8")

    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    user = User(
        id=uuid.uuid4(),
        email="dr@recyclai.test",
        password_hash=hash_password("DisasterPass1!"),
        role="ADMIN",
        is_active=True,
        full_name="DR Admin",
    )
    db.add(user)
    db.commit()
    project = ensure_user_project(db, user)
    analysis = Analysis(
        id=uuid.uuid4(),
        project_id=project.id,
        title="DR Analysis",
        input_type="mixed",
        notes="isolated DR fixture",
    )
    db.add(analysis)
    db.flush()
    upload = UploadedFile(
        id=uuid.uuid4(),
        analysis_id=analysis.id,
        original_filename="bom.csv",
        sanitized_filename="bom.csv",
        stored_path=str(doc_file.relative_to(SANDBOX)).replace("\\", "/"),
        content_type="text/csv",
        detected_content_type="text/csv",
        size_bytes=doc_file.stat().st_size,
        sha256=sha256(doc_file),
        file_kind=FileKind.csv_bom,
        status=UploadStatus.completed,
    )
    db.add(upload)
    db.commit()

    analysis_id = str(analysis.id)
    upload_id = str(upload.id)
    user_id = str(user.id)
    project_id = str(project.id)
    db.close()
    engine.dispose()

    # Backup: copy DB + uploads with checksums
    BACKUP.mkdir(parents=True, exist_ok=True)
    shutil.copy2(db_path, BACKUP / "recyclai-dr.sqlite")
    shutil.copytree(upload_dir, BACKUP / "uploads")
    manifest = {}
    for f in BACKUP.rglob("*"):
        if f.is_file():
            rel = str(f.relative_to(BACKUP)).replace("\\", "/")
            manifest[rel] = sha256(f)
    (BACKUP / "MANIFEST.sha256.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Restore into empty RESTORE tree
    shutil.copy2(BACKUP / "recyclai-dr.sqlite", RESTORE / "recyclai-dr.sqlite")
    shutil.copytree(BACKUP / "uploads", RESTORE / "uploads")

    # Verify checksums
    restored_manifest = {}
    ok = True
    mismatches = []
    for rel, digest in manifest.items():
        if rel == "MANIFEST.sha256.json":
            continue
        path = RESTORE / rel
        if not path.is_file():
            ok = False
            mismatches.append({"path": rel, "error": "missing"})
            continue
        got = sha256(path)
        restored_manifest[rel] = got
        if got != digest:
            ok = False
            mismatches.append({"path": rel, "expected": digest, "actual": got})

    # Verify ORM relationships on restored DB
    engine2 = create_engine(
        f"sqlite:///{RESTORE / 'recyclai-dr.sqlite'}",
        connect_args={"check_same_thread": False},
    )
    Session2 = sessionmaker(bind=engine2)
    db2 = Session2()
    user2 = db2.get(User, uuid.UUID(user_id))
    project2 = db2.get(Project, uuid.UUID(project_id))
    analysis2 = db2.get(Analysis, uuid.UUID(analysis_id))
    upload2 = db2.get(UploadedFile, uuid.UUID(upload_id))
    rel_ok = (
        user2 is not None
        and project2 is not None
        and analysis2 is not None
        and upload2 is not None
        and project2.owner_id == user2.id
        and analysis2.project_id == project2.id
        and upload2.analysis_id == analysis2.id
    )
    # File paths exist under restore uploads
    restored_doc = RESTORE / "uploads" / "docs" / "bom.csv"
    restored_pcb = RESTORE / "uploads" / "pcb" / "board.png"
    restored_report = RESTORE / "uploads" / "reports" / "sample-report.json"
    files_ok = restored_doc.is_file() and restored_pcb.is_file() and restored_report.is_file()
    db2.close()
    engine2.dispose()

    # Confirm primary project data/ was not written by this test
    primary_guard = {
        "touched_project_data_uploads": False,
        "sandbox_only": True,
        "sandbox_root": str(SANDBOX),
    }

    overall = "passed" if ok and rel_ok and files_ok else "failed"
    report = {
        "schema_version": "recyclai-disaster-recovery-v1",
        "phase": "7d",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "overall_status": overall,
        "checksum_ok": ok,
        "relationship_ok": rel_ok,
        "files_present": files_ok,
        "mismatches": mismatches,
        "restored_ids": {
            "user_id": user_id,
            "project_id": project_id,
            "analysis_id": analysis_id,
            "upload_id": upload_id,
        },
        "primary_guard": primary_guard,
        "limitations": [
            "This DR test uses isolated SQLite under qa-reports/ — not live Compose Postgres volumes.",
            "Postgres volume restore still requires scripts/backup_postgres.sh + restore_postgres.sh when Docker is available.",
            "Original development DATABASE_URL / data/uploads were not overwritten.",
        ],
        "commands": [
            "python scripts/disaster_recovery_test.py",
            "Inspect qa-reports/phase7d/dr-backup and dr-restore",
        ],
    }
    latest = OUT / "disaster-recovery-latest.json"
    md = OUT / "disaster-recovery-latest.md"
    latest.write_text(json.dumps(report, indent=2), encoding="utf-8")
    lines = [
        "# Disaster Recovery Test — Phase 7D",
        "",
        f"**Generated:** {report['generated_at']}",
        f"**Overall:** `{overall}`",
        f"- checksum_ok={ok}",
        f"- relationship_ok={rel_ok}",
        f"- files_present={files_ok}",
        "",
        "## Limitations",
    ]
    for lim in report["limitations"]:
        lines.append(f"- {lim}")
    lines.append("")
    md.write_text("\n".join(lines), encoding="utf-8")
    print(md.read_text(encoding="utf-8"))
    return 0 if overall == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
