"""store: the Queue brick's table in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`): its jobs. It writes only
its own table, `jobs`.

    store.add(...)      a job, queued; its id
    store.jobs()        every job, in the order it was asked
    store.running()     the jobs that run; store.next_queued() the first that waits
    store.get(id)       a job, or None
    store.claim(id, at) a queued job made running (False: another pass took it); store.set_pid(id, pid) (False: it is no longer running)
    store.end(id, state, at, rc, was=)   a job that was `running` (or `queued`) ended, once: False when it was not"""

from __future__ import annotations

import sqlite3
from contextlib import AbstractContextManager

from debussy.kernel.sqlite import Ledger

# The brick's part of the ledger's history: each constant is one entry of `debussy.schema.MIGRATIONS`. A change of this table is a
# new constant here and a new entry at the end of that tuple, never an edit of an old one. `state` is `model.STATES`, written twice:
# the table is the hard bound (`test_every_state_the_model_names_is_one_the_table_accepts`).
SCHEMA_V1 = """
    CREATE TABLE jobs (
      id INTEGER PRIMARY KEY AUTOINCREMENT, owner TEXT NOT NULL, command TEXT NOT NULL, cwd TEXT NOT NULL,
      state TEXT NOT NULL CHECK (state IN ('queued', 'running', 'done', 'cancelled', 'expired')),
      group_key TEXT NOT NULL DEFAULT '', requested_at TEXT NOT NULL, started_at TEXT, ended_at TEXT, pid INTEGER, returncode INTEGER,
      timeout_s INTEGER NOT NULL);
"""


class QueueStore:
    def __init__(self, ledger: Ledger):
        self._ledger = ledger
        self._db = ledger.db

    def transaction(self) -> AbstractContextManager[None]:
        """One write transaction on the ledger (BEGIN IMMEDIATE), kept whole or not at all."""
        return self._ledger.transaction()

    def add(self, owner: str, command: str, cwd: str, requested_at: str, timeout_s: int) -> int:
        cursor = self._db.execute(
            "INSERT INTO jobs (owner, command, cwd, state, requested_at, timeout_s) VALUES (?, ?, ?, 'queued', ?, ?)",
            (owner, command, cwd, requested_at, timeout_s),
        )
        assert cursor.lastrowid is not None
        return cursor.lastrowid

    def get(self, id: int) -> sqlite3.Row | None:
        row: sqlite3.Row | None = self._db.execute("SELECT * FROM jobs WHERE id = ?", (id,)).fetchone()
        return row

    def jobs(self) -> list[sqlite3.Row]:
        return self._db.execute("SELECT * FROM jobs ORDER BY id").fetchall()

    def running(self) -> list[sqlite3.Row]:
        return self._db.execute("SELECT * FROM jobs WHERE state = 'running' ORDER BY id").fetchall()

    def next_queued(self) -> sqlite3.Row | None:
        row: sqlite3.Row | None = self._db.execute("SELECT * FROM jobs WHERE state = 'queued' ORDER BY id LIMIT 1").fetchone()
        return row

    def claim(self, id: int, at: str) -> bool:
        return (
            self._db.execute("UPDATE jobs SET state = 'running', started_at = ? WHERE id = ? AND state = 'queued'", (at, id)).rowcount == 1
        )

    def set_pid(self, id: int, pid: int) -> bool:
        return self._db.execute("UPDATE jobs SET pid = ? WHERE id = ? AND state = 'running'", (pid, id)).rowcount == 1

    def end(self, id: int, state: str, at: str, returncode: int | None, was: str = "running") -> bool:
        return (
            self._db.execute(
                "UPDATE jobs SET state = ?, ended_at = ?, returncode = ? WHERE id = ? AND state = ?", (state, at, returncode, id, was)
            ).rowcount
            == 1
        )
