#!/usr/bin/env python3
"""Verify backup integrity via accompanying .sha256 files."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("Usage: verify_backup.py <backup-file> [<backup-file>...]")
        return 2
    failed = 0
    for raw in argv[1:]:
        path = Path(raw)
        checksum = path.with_suffix(path.suffix + ".sha256")
        if path.suffix == ".gz" and path.name.endswith(".sql.gz"):
            checksum = Path(str(path) + ".sha256")
        if not checksum.exists():
            # also try file.sha256 literally
            checksum = Path(str(path) + ".sha256")
        if not path.exists():
            print(f"MISSING {path}")
            failed += 1
            continue
        if not checksum.exists():
            print(f"NO_CHECKSUM {path}")
            failed += 1
            continue
        expected = checksum.read_text(encoding="utf-8").split()[0].strip()
        actual = sha256_file(path)
        if actual == expected:
            print(f"OK {path}")
        else:
            print(f"FAIL {path} expected={expected} actual={actual}")
            failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
