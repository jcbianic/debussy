"""store: the runtime's one table in Debussy's ledger (`debussy.schema`): the instance's mode on this machine, dev or production (the
dev mode goes, ADR 0064 D2; the table keeps its name, `instance_mode`). The
definition does not say it: `debussy.toml` is the repository's, the same for everyone who runs the instance, while the mode is each
machine's (the Director runs it as a dev instance, from a clone of Debussy; the others run it in production, pinned to a tag). One
row, the checkout of Debussy it runs from here, or none: production. It writes only its own table, `instance_mode`; `Runtime` holds
the ledger's lock around it.

    store.runs_from()             the checkout the instance runs from on this machine, or None
    store.set_runs_from(checkout) (None: back to production)
    read_runs_from(path)          the same, read from the ledger's file as a plain file: read-only, no migration, so that any
                                  Debussy reads it, older or newer than the ledger (`debussy` hands a dev instance's commands over)"""

from __future__ import annotations

import sqlite3
from contextlib import AbstractContextManager, closing
from pathlib import Path

from debussy.kernel.sqlite import Ledger

# The runtime's part of the ledger's history: each constant is one entry of `debussy.schema.MIGRATIONS`. A change of this table is a
# new constant here and a new entry at the end of that tuple, never an edit of an old one.
SCHEMA_V1 = """
    CREATE TABLE instance_mode (id INTEGER PRIMARY KEY CHECK (id = 1), checkout TEXT NOT NULL);
"""


class RuntimeStore:
    def __init__(self, ledger: Ledger):
        self._ledger = ledger
        self._db = ledger.db

    def transaction(self) -> AbstractContextManager[None]:
        """One write transaction on the ledger (BEGIN IMMEDIATE), kept whole or not at all."""
        return self._ledger.transaction()

    def runs_from(self) -> Path | None:
        r = self._db.execute("SELECT checkout FROM instance_mode WHERE id = 1").fetchone()
        return Path(r["checkout"]) if r else None

    def set_runs_from(self, checkout: Path | None) -> None:
        if checkout is None:
            self._db.execute("DELETE FROM instance_mode")
        else:
            self._db.execute("INSERT OR REPLACE INTO instance_mode (id, checkout) VALUES (1, ?)", (str(checkout),))


def read_runs_from(path: Path) -> Path | None:
    """None as well when there is no ledger there yet, or it holds no mode (a ledger of a Debussy before it): production."""
    if not path.is_file():
        return None
    try:
        with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)) as db:
            r = db.execute("SELECT checkout FROM instance_mode WHERE id = 1").fetchone()
    except sqlite3.Error:
        return None
    return Path(r[0]) if r else None
