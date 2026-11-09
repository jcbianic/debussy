"""store: the account's table in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`): the quota's samples, a row per
window of a reading kept, in and out as `model.Sample`. It writes only its own table, `quota_samples`.

    store.last()               the newest reading kept: its instant, or None
    store.since(at)            the samples from `at` on, oldest first
    store.add(samples); store.drop(at); store.prune(before)"""

from __future__ import annotations

from collections.abc import Iterable
from contextlib import AbstractContextManager

from debussy.account.model import Sample
from debussy.kernel.sqlite import Ledger

# The account's part of the ledger's history: each constant is one entry of `debussy.schema.MIGRATIONS`. A change of this table is a
# new constant here and a new entry at the end of that tuple, never an edit of an old one.
SCHEMA_V1 = """
    CREATE TABLE quota_samples (
      at TEXT NOT NULL, kind TEXT NOT NULL, used REAL NOT NULL, resets_at TEXT NOT NULL DEFAULT '', PRIMARY KEY (at, kind));
"""


class QuotaStore:
    def __init__(self, ledger: Ledger):
        self._ledger = ledger
        self._db = ledger.db

    def transaction(self) -> AbstractContextManager[None]:
        """One write transaction on the ledger (BEGIN IMMEDIATE), kept whole or not at all."""
        return self._ledger.transaction()

    def last(self) -> str | None:
        r = self._db.execute("SELECT MAX(at) FROM quota_samples").fetchone()
        return r[0] if r else None

    def since(self, at: str) -> list[Sample]:
        rows = self._db.execute("SELECT at, kind, used, resets_at FROM quota_samples WHERE at >= ? ORDER BY at, kind", (at,))
        return [Sample(*r) for r in rows]

    def add(self, samples: Iterable[Sample]) -> None:
        rows = [(s.at, s.kind, s.used, s.resets_at) for s in samples]
        self._db.executemany("INSERT INTO quota_samples (at, kind, used, resets_at) VALUES (?, ?, ?, ?)", rows)

    def drop(self, at: str) -> None:
        self._db.execute("DELETE FROM quota_samples WHERE at = ?", (at,))

    def prune(self, before: str) -> int:
        return self._db.execute("DELETE FROM quota_samples WHERE at < ?", (before,)).rowcount
