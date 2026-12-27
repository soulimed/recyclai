# Database & File Backup / Restore — Phase 7B

Backups are **never auto-deleted**.

## PostgreSQL

```bash
export POSTGRES_PASSWORD=...
./scripts/backup_postgres.sh
# → backups/postgres/recyclai-<stamp>.sql.gz + .sha256

./scripts/restore_postgres.sh backups/postgres/recyclai-<stamp>.sql.gz
```

## Application files

```bash
# Linux/macOS
./scripts/backup_files.sh
./scripts/restore_files.sh backups/files/recyclai-files-<stamp>.tar.gz

# Windows
powershell -File scripts/backup_files.ps1
```

Covers `data/uploads` (documents, report artifacts) and `data/vision`.

## Integrity verification

```bash
python scripts/verify_backup.py path/to/backup.file
```

Compares file digest to sibling `.sha256`.

## Docker volumes

To back up Compose volumes, stop writers or use `docker run --volumes-from` / volume mount copy. Prefer `pg_dump` for DB consistency.

## Recovery checklist

1. Verify checksum.
2. Restore DB **or** files as needed (order: DB schema/data, then files).
3. Confirm `GET /ready` and sample report download.
4. Keep the original backup intact.
