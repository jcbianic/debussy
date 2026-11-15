"""backup: the ledger kept before an update (ADR 0064 D6): a consistent copy of `debussy.sqlite` taken while Debussy runs (SQLite's own
backup of the open connection, which the caller holds the lock of), named by the version it was kept at, in the runtime's `backups/`.

    save(db, folder, version)   the copy `folder/debussy-<version>.sqlite`, made again if one is there; its path"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path


def save(db: sqlite3.Connection, folder: Path, version: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    kept = folder / f"debussy-{version}.sqlite"
    kept.unlink(missing_ok=True)
    with closing(sqlite3.connect(kept)) as copy:
        db.backup(copy)
    return kept
