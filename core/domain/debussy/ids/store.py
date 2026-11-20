"""store: the module Ids's table in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`). It writes only its own table,
`ids`, and opens no transaction: an id is inscribed in the caller's, or in one the service opens for it.

    store.has("k7m2qx")                  # the kind it was inscribed under, or None
    store.add("k7m2qx", "thing", at)     # inscribed; a second inscription of an id is the ledger's refusal"""

from __future__ import annotations

import sqlite3

from debussy.kernel.sqlite import Ledger

# The module's part of the ledger's history: each constant is one entry of `debussy.schema.MIGRATIONS`, never edited once shipped. An id
# is one for the whole registry, whatever its kind: the primary key.
SCHEMA_V1 = """
    CREATE TABLE ids (id TEXT PRIMARY KEY, kind TEXT NOT NULL, at TEXT NOT NULL);
"""


class IdStore:
    def __init__(self, ledger: Ledger):
        self._ledger = ledger

    @property
    def _db(self) -> sqlite3.Connection:
        return self._ledger.db

    def has(self, id: str) -> str | None:
        row = self._db.execute("SELECT kind FROM ids WHERE id = ?", (id,)).fetchone()
        return None if row is None else str(row["kind"])

    def add(self, id: str, kind: str, at: str) -> None:
        self._db.execute("INSERT INTO ids (id, kind, at) VALUES (?, ?, ?)", (id, kind, at))
