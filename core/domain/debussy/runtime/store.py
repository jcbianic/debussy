"""store: the runtime's one table in Debussy's ledger (`debussy.schema`): the instance's mode on this machine, dev or production (the
dev mode goes, ADR 0064 D2; the table keeps its name, `instance_mode`). The
definition does not say it: `debussy.toml` is the repository's, the same for everyone who runs the instance, while the mode is each
machine's (the Director runs it as a dev instance, from a clone of Debussy; the others run it in production, pinned to a tag). One
row, the checkout of Debussy it runs from here, or none: production. It writes only its own table, `instance_mode`; `Runtime` holds
the ledger's lock around it.

    store.runs_from()             the checkout the instance runs from on this machine, or None
    store.set_runs_from(checkout) (None: back to production)
    read_runs_from(path)          the same, read from the ledger's file as a plain file: read-only, no migration, so that any
                                  Debussy reads it, older or newer than the ledger (`debussy` hands a dev instance's commands over)
    store.set_engine(engine)      the Debussy that serves this ledger: its root, version, commit and the time it said so (SCHEMA_V2)
    read_engine(path)             the same, read as a plain file, None when the file, the table or the row is not there"""

from __future__ import annotations

import sqlite3
from contextlib import AbstractContextManager, closing
from pathlib import Path
from typing import NamedTuple

from debussy.kernel.sqlite import Ledger

# The runtime's part of the ledger's history: each constant is one entry of `debussy.schema.MIGRATIONS`. A change of this table is a
# new constant here and a new entry at the end of that tuple, never an edit of an old one.
SCHEMA_V1 = """
    CREATE TABLE instance_mode (id INTEGER PRIMARY KEY CHECK (id = 1), checkout TEXT NOT NULL);
"""

# The Debussy that serves the ledger, one row: where its code lives, what it is, when `init_ledger` said so (ADR 0064, card 77).
SCHEMA_V2 = """
    CREATE TABLE debussy_engine (
        id INTEGER PRIMARY KEY CHECK (id = 1), root TEXT NOT NULL, version TEXT NOT NULL, commit_id TEXT NOT NULL, at TEXT NOT NULL
    );
"""


class Engine(NamedTuple):
    """The Debussy that serves a ledger: the root its code lives under, its version, its commit ('' in a checkout) and since when."""

    root: Path
    version: str
    commit: str
    at: str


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

    def set_engine(self, engine: Engine) -> None:
        self._db.execute(
            "INSERT OR REPLACE INTO debussy_engine (id, root, version, commit_id, at) VALUES (1, ?, ?, ?, ?)",
            (str(engine.root), engine.version, engine.commit, engine.at),
        )


def read_engine(path: Path) -> Engine | None:
    """The engine the ledger at `path` names, read as a plain file (read-only, no migration); None when there is none to compare."""
    if not path.is_file():
        return None
    try:
        with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)) as db:
            r = db.execute("SELECT root, version, commit_id, at FROM debussy_engine WHERE id = 1").fetchone()
    except sqlite3.Error:
        return None
    return Engine(Path(r[0]), r[1], r[2], r[3]) if r else None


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
