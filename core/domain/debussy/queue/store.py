"""store: the Queue brick's table in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`): its jobs. It writes only
its own table, `jobs`.

    store.add(...)      a job, queued, with the group, the share and the environment it was born with; its id
    store.live()        the jobs that wait or run; store.ended(last) the last that ended (None: every one); both in the order they were asked
    store.running()     the jobs that run; store.queued() those that wait, in the order they were asked
    store.get(id)       a job, or None
    store.claim(id, at) a queued job made running (False: another pass took it); store.set_pid(id, pid) (False: it is no longer running)
    store.pause(at)     the line held since `at` (the first stamp stays); store.resume() lets it run
    store.ceilings()    the ceilings the Director set (a row of `queue_ceilings`, or None); store.set_ceiling(name, value|None)
    store.of(owners)    every job these owners asked, by the owner index
    store.untold()      the detached jobs that ended and were not told to their owner; store.told(id, at) marks one told (False: it was)
    store.end(id, state, at, rc, was=, peak_mib=, stopped_by=)   a job that was `running` (or `queued`) ended, once: False when it was not"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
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

# The instance's ceilings: one row, a column each, null for what was not set (the environment's, else the code's). The bounds are
# `model.CAP_*`, `TIMEOUT_*` and `HOLD_LEVELS`, written twice: these constraints are the hard ones (a migration is never rewritten).
SCHEMA_V2 = """
    CREATE TABLE queue_ceilings (
      id INTEGER PRIMARY KEY CHECK (id = 1), cap INTEGER CHECK (cap BETWEEN 1 AND 8),
      timeout_s INTEGER CHECK (timeout_s BETWEEN 60 AND 86400), hold_at TEXT CHECK (hold_at IN ('warn', 'bad')));
"""

# The terms of a job's group, copied when it was queued (a board's id and its share of the jobs running at once; empty and 0: none).
SCHEMA_V3 = """
    ALTER TABLE jobs ADD COLUMN group_share INTEGER NOT NULL DEFAULT 0;
"""

# The environment a job was asked in, as JSON: the caller's (its PATH, its variables), which the job runs in whichever process starts it.
SCHEMA_V4 = """
    ALTER TABLE jobs ADD COLUMN env TEXT NOT NULL DEFAULT '{}';
"""

# What a job's memory came to (ADR 0052, D9): the limit it was born with (0: none), the most its tree weighed (null: never measured), and
# `stopped_by`, `memory` for a job the queue killed for it. `stopped_by` is `model`'s `Stopped`, written twice.
SCHEMA_V5 = """
    ALTER TABLE jobs ADD COLUMN mem_limit_mib INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE jobs ADD COLUMN peak_mib INTEGER;
    ALTER TABLE jobs ADD COLUMN stopped_by TEXT NOT NULL DEFAULT '' CHECK (stopped_by IN ('', 'memory'));
"""

# The memory ceiling the Director sets (ADR 0052, D9): 0 (no limit) or `model.MEM_*`, written twice, null for what was not set.
SCHEMA_V6 = """
    ALTER TABLE queue_ceilings ADD COLUMN mem_mib INTEGER CHECK (mem_mib = 0 OR mem_mib BETWEEN 64 AND 1048576);
"""

# A job asked with `--detach` (its owner left to do something else, and is told when it ends), and when it was told (null: not yet).
SCHEMA_V7 = """
    ALTER TABLE jobs ADD COLUMN detached INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE jobs ADD COLUMN told_at TEXT;
"""

# A job's label, a few words that say what it is for (null: none, which every job born before had).
SCHEMA_V8 = """
    ALTER TABLE jobs ADD COLUMN label TEXT;
"""

# The jobs by state, in the order they were asked: the line (`queued`, `running`) is read at every pass and every ask without scanning
# every job that ever ran; and the detached jobs not told yet, few, apart (`untold` names it: with no statistics, SQLite would take
# `jobs_state` and read every job that ended).
SCHEMA_V9 = """
    CREATE INDEX jobs_state ON jobs(state, id);
    CREATE INDEX jobs_untold ON jobs(id) WHERE detached = 1 AND told_at IS NULL;
"""

# The pause of the line (ADR 0052, amended): since when the Director holds it, null when it runs. Not a ceiling: `reset` never touches it.
SCHEMA_V10 = """
    ALTER TABLE queue_ceilings ADD COLUMN paused_at TEXT;
"""

# Who a job is for, as a person reads it, copied when it was queued (ADR 0052, card 88): the owner's name, and the places to show beside
# it as JSON, a list of `[key, name]`. Empty: a job from before, shown by its key.
SCHEMA_V11 = """
    ALTER TABLE jobs ADD COLUMN owner_name TEXT NOT NULL DEFAULT '';
    ALTER TABLE jobs ADD COLUMN owner_where TEXT NOT NULL DEFAULT '[]';
"""

# The jobs of an owner, in the order they were asked: a card's timeline reads those of its sessions every few seconds, and a table that is
# never purged is not read whole for it (`of` names the index, as `untold` does).
SCHEMA_V12 = """
    CREATE INDEX jobs_owner ON jobs(owner, id);
"""

_CEILING_COLUMNS = {
    "cap": "cap",
    "timeout": "timeout_s",
    "hold_at": "hold_at",
    "mem": "mem_mib",
}  # what the Director names, the column that holds it


class QueueStore:
    def __init__(self, ledger: Ledger):
        self._ledger = ledger
        self._db = ledger.db

    def transaction(self) -> AbstractContextManager[None]:
        """One write transaction on the ledger (BEGIN IMMEDIATE), kept whole or not at all."""
        return self._ledger.transaction()

    def add(
        self,
        owner: str,
        command: str,
        cwd: str,
        requested_at: str,
        timeout_s: int,
        group: str = "",
        share: int = 0,
        env: str = "{}",
        mem_limit_mib: int = 0,
        detached: bool = False,
        owner_name: str = "",
        owner_where: str = "[]",
    ) -> int:
        cursor = self._db.execute(
            "INSERT INTO jobs (owner, command, cwd, state, requested_at, timeout_s, group_key, group_share, env, mem_limit_mib, detached, owner_name, owner_where)"
            " VALUES (?, ?, ?, 'queued', ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (owner, command, cwd, requested_at, timeout_s, group, share, env, mem_limit_mib, int(detached), owner_name, owner_where),
        )
        assert cursor.lastrowid is not None
        return cursor.lastrowid

    def ceilings(self) -> sqlite3.Row | None:
        row: sqlite3.Row | None = self._db.execute("SELECT * FROM queue_ceilings WHERE id = 1").fetchone()
        return row

    def set_ceiling(self, name: str, value: int | str | None) -> None:
        column = _CEILING_COLUMNS[name]  # a name of `model.CEILINGS`: never the caller's text in the SQL
        self._db.execute(
            f"INSERT INTO queue_ceilings (id, {column}) VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET {column} = excluded.{column}", (value,)
        )

    def pause(self, at: str) -> None:
        """Hold the line since `at`; already held, the first stamp stays."""
        self._db.execute(
            "INSERT INTO queue_ceilings (id, paused_at) VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET paused_at = COALESCE(paused_at, excluded.paused_at)",
            (at,),
        )

    def resume(self) -> None:
        self._db.execute("UPDATE queue_ceilings SET paused_at = NULL WHERE id = 1")

    def get(self, id: int) -> sqlite3.Row | None:
        row: sqlite3.Row | None = self._db.execute("SELECT * FROM jobs WHERE id = ?", (id,)).fetchone()
        return row

    def live(self) -> list[sqlite3.Row]:
        """The jobs that wait or run, in the order they were asked."""
        return self._db.execute("SELECT * FROM jobs WHERE state IN ('queued', 'running') ORDER BY id").fetchall()

    def ended(self, last: int | None) -> list[sqlite3.Row]:
        """The `last` jobs that ended (None: every one), in the order they were asked: read from the newest back, and no further."""
        sql = "SELECT * FROM (SELECT * FROM jobs WHERE state NOT IN ('queued', 'running') ORDER BY id DESC LIMIT ?) ORDER BY id"
        return self._db.execute(sql, (-1 if last is None else last,)).fetchall()

    def running(self) -> list[sqlite3.Row]:
        return self._db.execute("SELECT * FROM jobs WHERE state = 'running' ORDER BY id").fetchall()

    def queued(self) -> list[sqlite3.Row]:
        return self._db.execute("SELECT * FROM jobs WHERE state = 'queued' ORDER BY id").fetchall()

    def of(self, owners: Sequence[str]) -> list[sqlite3.Row]:
        """Every job these owners asked, live or ended, in the order they were asked, by the owner index."""
        marks = ", ".join("?" * len(owners))
        return self._db.execute(f"SELECT * FROM jobs INDEXED BY jobs_owner WHERE owner IN ({marks}) ORDER BY id", tuple(owners)).fetchall()

    def untold(self) -> list[sqlite3.Row]:
        """The detached jobs that ended (and were not cancelled) and were not told to their owner yet, in the order they were asked."""
        return self._db.execute(
            "SELECT * FROM jobs INDEXED BY jobs_untold WHERE detached = 1 AND told_at IS NULL AND state IN ('done', 'expired') ORDER BY id"
        ).fetchall()

    def told(self, id: int, at: str) -> bool:
        return self._db.execute("UPDATE jobs SET told_at = ? WHERE id = ? AND told_at IS NULL", (at, id)).rowcount == 1

    def claim(self, id: int, at: str) -> bool:
        return (
            self._db.execute("UPDATE jobs SET state = 'running', started_at = ? WHERE id = ? AND state = 'queued'", (at, id)).rowcount == 1
        )

    def set_pid(self, id: int, pid: int) -> bool:
        return self._db.execute("UPDATE jobs SET pid = ? WHERE id = ? AND state = 'running'", (pid, id)).rowcount == 1

    def end(
        self,
        id: int,
        state: str,
        at: str,
        returncode: int | None,
        was: str = "running",
        peak_mib: int | None = None,
        stopped_by: str = "",
    ) -> bool:
        return (
            self._db.execute(
                "UPDATE jobs SET state = ?, ended_at = ?, returncode = ?, peak_mib = ?, stopped_by = ? WHERE id = ? AND state = ?",
                (state, at, returncode, peak_mib, stopped_by, id, was),
            ).rowcount
            == 1
        )
