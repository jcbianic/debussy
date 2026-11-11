"""store: the Queue brick's table in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`): its jobs. It writes only
its own table, `jobs`.

    store.jobs()     every job, in the order it was asked"""

from __future__ import annotations

import sqlite3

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
        self._db = ledger.db

    def jobs(self) -> list[sqlite3.Row]:
        return self._db.execute("SELECT * FROM jobs ORDER BY id").fetchall()
