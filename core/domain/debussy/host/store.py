"""store: the Host brick's table in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`): its samples, a reading
each, rows in and out as `model.Reading`. It writes only its own table, `host_samples`.

    store.last()               the newest sample's instant, or None
    store.since(at)            the samples from `at` on, oldest first
    store.add(reading); store.prune(before)"""

from __future__ import annotations

import sqlite3
from contextlib import AbstractContextManager

from debussy.host.model import Reading
from debussy.kernel.sqlite import Ledger

# The brick's part of the ledger's history: each constant is one entry of `debussy.schema.MIGRATIONS`. A change of this table is a
# new constant here and a new entry at the end of that tuple, never an edit of an old one.
SCHEMA_V1 = """
    CREATE TABLE host_samples (
      at TEXT PRIMARY KEY, cores INTEGER NOT NULL, load REAL, cpu_wait REAL, mem_total INTEGER, mem_available INTEGER,
      swap_total INTEGER, swap_used INTEGER, disk_used INTEGER, disk_free INTEGER);
"""

# The columns of V1, listed: the readings' sensors are not written until the history keeps temperatures.
_COLUMNS = (
    "at", "cores", "load", "cpu_wait", "mem_total", "mem_available", "swap_total", "swap_used", "disk_used", "disk_free",
)  # fmt: skip


class HostStore:
    def __init__(self, ledger: Ledger):
        self._ledger = ledger
        self._db = ledger.db

    def transaction(self) -> AbstractContextManager[None]:
        """One write transaction on the ledger (BEGIN IMMEDIATE), kept whole or not at all."""
        return self._ledger.transaction()

    def last(self) -> str | None:
        r = self._db.execute("SELECT MAX(at) FROM host_samples").fetchone()
        return r[0] if r else None

    def since(self, at: str) -> list[Reading]:
        return [_reading(r) for r in self._db.execute("SELECT * FROM host_samples WHERE at >= ? ORDER BY at", (at,))]

    def add(self, r: Reading) -> None:
        marks = ", ".join("?" * len(_COLUMNS))
        self._db.execute(f"INSERT INTO host_samples ({', '.join(_COLUMNS)}) VALUES ({marks})", [getattr(r, c) for c in _COLUMNS])

    def prune(self, before: str) -> int:
        return self._db.execute("DELETE FROM host_samples WHERE at < ?", (before,)).rowcount


def _reading(r: sqlite3.Row) -> Reading:
    return Reading(**{c: r[c] for c in _COLUMNS})
