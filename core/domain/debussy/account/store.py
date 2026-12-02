"""store: the account's tables in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`): the quota's samples, a row per
window of a reading kept, in and out as `model.Sample`, and one row, the probe's last reading and how it went (`QuotaStore`); and one
row, the account the instance expects and the one Claude Code was last seen logged in to (`AccountStore`). It writes only its own
tables, `quota_samples`, `quota_probe`, `account` and `quota_pace`.

    QuotaStore(ledger, harness): the tables of one harness; each call below sees its rows alone
    store.last()               the newest reading kept: its instant, or None
    store.since(at)            the samples from `at` on, oldest first
    store.add(samples); store.drop(at); store.prune(before)
    store.probed()             the probe's last reading (its JSON, or None), when it last tried, and why it failed ("" it did not)
    store.keep_probe(reading, at, problem)   how the probe went at `at`; one that read nothing keeps the former reading

    store.expected()           model.Expected, whether they differ computed
    store.expect(email)        the account to expect ("" none)
    store.saw(email, at)       who Claude Code was logged in to when it was asked ("" nobody)
    store.pacing()             model.Pacing, burn on the seven-day window when none was set
    store.pace(mode, kind, at) the pace asked of the quota"""

from __future__ import annotations

from collections.abc import Iterable
from contextlib import AbstractContextManager

from debussy.account.model import Expected, Pacing, Sample, expected_of
from debussy.kernel.sqlite import Ledger

# The account's part of the ledger's history: each constant is one entry of `debussy.schema.MIGRATIONS`. A change of this table is a
# new constant here and a new entry at the end of that tuple, never an edit of an old one.
SCHEMA_V1 = """
    CREATE TABLE quota_samples (
      at TEXT NOT NULL, kind TEXT NOT NULL, used REAL NOT NULL, resets_at TEXT NOT NULL DEFAULT '', PRIMARY KEY (at, kind));
"""
SCHEMA_V2 = """
    CREATE TABLE account (
      id INTEGER PRIMARY KEY CHECK (id = 1), expected TEXT NOT NULL DEFAULT '', seen TEXT NOT NULL DEFAULT '', seen_at TEXT);
"""
# The probe's last reading and how it went, which the CLI and the gateway both read: in the ledger, not a file of the runtime.
SCHEMA_V3 = """
    CREATE TABLE quota_probe (
      id INTEGER PRIMARY KEY CHECK (id = 1), reading TEXT, probed_at TEXT NOT NULL, problem TEXT NOT NULL DEFAULT '');
"""
# The pace the Director asks of the quota: one row, none until set (burn on the seven-day window).
SCHEMA_V4 = """
    CREATE TABLE quota_pace (
      id INTEGER PRIMARY KEY CHECK (id = 1), mode TEXT NOT NULL CHECK (mode IN ('burn', 'target')),
      kind TEXT NOT NULL CHECK (kind IN ('five_hour', 'seven_day')), set_at TEXT NOT NULL);
"""
# A harness of its own for each reading (card 286): both tables rebuilt, the rows they held are Claude's. `quota_probe.id` stays, a mere
# alias of the rowid, for the rows that name it; `harness` is what is unique now.
SCHEMA_V5 = """
    CREATE TABLE quota_probe_v5 (
      id INTEGER PRIMARY KEY, harness TEXT NOT NULL DEFAULT 'claude' UNIQUE, reading TEXT, probed_at TEXT NOT NULL,
      problem TEXT NOT NULL DEFAULT '');
    INSERT INTO quota_probe_v5 (id, reading, probed_at, problem) SELECT id, reading, probed_at, problem FROM quota_probe;
    DROP TABLE quota_probe;
    ALTER TABLE quota_probe_v5 RENAME TO quota_probe;
    CREATE TABLE quota_samples_v5 (
      harness TEXT NOT NULL DEFAULT 'claude', at TEXT NOT NULL, kind TEXT NOT NULL, used REAL NOT NULL,
      resets_at TEXT NOT NULL DEFAULT '', PRIMARY KEY (harness, at, kind));
    INSERT INTO quota_samples_v5 (at, kind, used, resets_at) SELECT at, kind, used, resets_at FROM quota_samples;
    DROP TABLE quota_samples;
    ALTER TABLE quota_samples_v5 RENAME TO quota_samples;
"""


class QuotaStore:
    """The quota's tables, those of one harness: every query is filtered by it."""

    def __init__(self, ledger: Ledger, harness: str):
        self._ledger = ledger
        self._db = ledger.db
        self._harness = harness

    def transaction(self) -> AbstractContextManager[None]:
        """One write transaction on the ledger (BEGIN IMMEDIATE), kept whole or not at all."""
        return self._ledger.transaction()

    def last(self) -> str | None:
        r = self._db.execute("SELECT MAX(at) FROM quota_samples WHERE harness = ?", (self._harness,)).fetchone()
        return r[0] if r else None

    def since(self, at: str) -> list[Sample]:
        rows = self._db.execute(
            "SELECT at, kind, used, resets_at FROM quota_samples WHERE harness = ? AND at >= ? ORDER BY at, kind",
            (self._harness, at),
        )
        return [Sample(*r) for r in rows]

    def add(self, samples: Iterable[Sample]) -> None:
        rows = [(self._harness, s.at, s.kind, s.used, s.resets_at) for s in samples]
        self._db.executemany("INSERT INTO quota_samples (harness, at, kind, used, resets_at) VALUES (?, ?, ?, ?, ?)", rows)

    def drop(self, at: str) -> None:
        self._db.execute("DELETE FROM quota_samples WHERE harness = ? AND at = ?", (self._harness, at))

    def prune(self, before: str) -> int:
        return self._db.execute("DELETE FROM quota_samples WHERE harness = ? AND at < ?", (self._harness, before)).rowcount

    def probed(self) -> tuple[str | None, str | None, str]:
        r = self._db.execute("SELECT reading, probed_at, problem FROM quota_probe WHERE harness = ?", (self._harness,)).fetchone()
        return (r["reading"], r["probed_at"], r["problem"]) if r else (None, None, "")

    def keep_probe(self, reading: str | None, at: str, problem: str) -> None:
        self._db.execute(
            "INSERT INTO quota_probe (harness, reading, probed_at, problem) VALUES (?, ?, ?, ?) ON CONFLICT (harness) DO UPDATE SET "
            "reading = COALESCE(excluded.reading, quota_probe.reading), probed_at = excluded.probed_at, problem = excluded.problem",
            (self._harness, reading, at, problem),
        )


class AccountStore:
    def __init__(self, ledger: Ledger):
        self._ledger = ledger
        self._db = ledger.db

    def expected(self) -> Expected:
        r = self._db.execute("SELECT expected, seen, seen_at FROM account WHERE id = 1").fetchone()
        return expected_of(r["expected"], r["seen"], r["seen_at"]) if r else Expected()

    def expect(self, email: str) -> None:
        self._db.execute(
            "INSERT INTO account (id, expected) VALUES (1, ?) ON CONFLICT (id) DO UPDATE SET expected = excluded.expected", (email,)
        )

    def saw(self, email: str, at: str) -> None:
        """Who Claude Code was seen logged in to, kept in a transaction of its own: `show` is a GET, which reads apart, and a write
        outside a transaction is refused there (ADR 0095)."""
        with self._ledger.transaction():
            self._db.execute(
                "INSERT INTO account (id, seen, seen_at) VALUES (1, ?, ?) "
                "ON CONFLICT (id) DO UPDATE SET seen = excluded.seen, seen_at = excluded.seen_at",
                (email, at),
            )

    def pacing(self) -> Pacing:
        r = self._db.execute("SELECT mode, kind, set_at FROM quota_pace WHERE id = 1").fetchone()
        return Pacing(mode=r["mode"], kind=r["kind"], set_at=r["set_at"]) if r else Pacing()

    def pace(self, mode: str, kind: str, at: str) -> None:
        self._db.execute(
            "INSERT INTO quota_pace (id, mode, kind, set_at) VALUES (1, ?, ?, ?) "
            "ON CONFLICT (id) DO UPDATE SET mode = excluded.mode, kind = excluded.kind, set_at = excluded.set_at",
            (mode, kind, at),
        )
