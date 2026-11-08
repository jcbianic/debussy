"""session_store: the session ledger in one SQLite file.

`SqliteSessionStore` keeps `sessions`, `runs`, `events` (an append-only trail) and `messages` (what was told and no run has read
yet), in WAL mode with a busy timeout. The schema is numbered by `PRAGMA user_version`. A path of `:memory:` is a private
database for a test. One connection is shared by the threads of a process (the gateway's), so a caller serialises its use.

    store.session("card-12")                      # by uuid, name or a unique prefix of four characters or more
    store.sessions(closed=False, status="running")
    store.messages.add(Message(...)); store.messages.pending(sid)    # the queue, on the same connection and transactions"""
from __future__ import annotations

import contextlib
import sqlite3
from pathlib import Path
from typing import Iterable, Iterator, Optional

from debussy.domain.session import Caller, Event, Message, Run, SessionEntry

MIN_PREFIX = 4   # a session is addressed by a unique prefix of its uuid from this many characters
FILTERS = ("status", "name", "cwd", "model", "thread")

SCHEMA_V1 = """
    CREATE TABLE sessions (
      id TEXT PRIMARY KEY, name TEXT NOT NULL, status TEXT NOT NULL, started_at TEXT NOT NULL, ended_at TEXT,
      cost_usd REAL NOT NULL DEFAULT 0, cwd TEXT NOT NULL DEFAULT '', model TEXT NOT NULL DEFAULT '', thread TEXT NOT NULL DEFAULT '',
      owner_kind TEXT NOT NULL, owner_session TEXT NOT NULL DEFAULT '', owner_entry TEXT NOT NULL DEFAULT '',
      closed_at TEXT, closed_by_kind TEXT NOT NULL DEFAULT 'director', closed_by_session TEXT NOT NULL DEFAULT '',
      closed_by_entry TEXT NOT NULL DEFAULT '', closed_reason TEXT NOT NULL DEFAULT '');
    CREATE INDEX sessions_status ON sessions(status, started_at);
    CREATE INDEX sessions_name ON sessions(name);
    CREATE INDEX sessions_thread ON sessions(thread);
    CREATE UNIQUE INDEX sessions_live_name ON sessions(name) WHERE closed_at IS NULL;
    CREATE TABLE runs (
      id TEXT PRIMARY KEY, session_id TEXT NOT NULL REFERENCES sessions(id), n INTEGER NOT NULL, status TEXT NOT NULL,
      started_at TEXT NOT NULL, ended_at TEXT, cost_usd REAL, turns INTEGER, result TEXT NOT NULL DEFAULT '', pid INTEGER,
      exit_code INTEGER, transcript TEXT,
      by_kind TEXT NOT NULL, by_session TEXT NOT NULL DEFAULT '', by_entry TEXT NOT NULL DEFAULT '',
      UNIQUE (session_id, n));
    CREATE TABLE events (
      id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, actor_kind TEXT NOT NULL, actor_session TEXT NOT NULL DEFAULT '',
      actor_entry TEXT NOT NULL DEFAULT '', verb TEXT NOT NULL, session_id TEXT NOT NULL DEFAULT '',
      run_id TEXT NOT NULL DEFAULT '', outcome TEXT NOT NULL DEFAULT 'ok', detail TEXT NOT NULL DEFAULT '');
    CREATE INDEX events_session ON events(session_id, id);
    CREATE TABLE messages (
      id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL REFERENCES sessions(id), at TEXT NOT NULL,
      sender TEXT NOT NULL, body TEXT NOT NULL,
      state TEXT NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'delivered')),
      run_id TEXT NOT NULL DEFAULT '', delivered_at TEXT);
    CREATE INDEX messages_pending ON messages(state, session_id, id);
"""

# The schema is a list of migrations; the file's `PRAGMA user_version` says how many were applied. A new version of the ledger is a new
# entry here, never an edit of an old one: `SqliteSessionStore` applies the missing ones in order, each in its own transaction.
SCHEMA_V2 = "ALTER TABLE sessions ADD COLUMN effort TEXT NOT NULL DEFAULT '';"

MIGRATIONS = (SCHEMA_V1, SCHEMA_V2)
SCHEMA_VERSION = len(MIGRATIONS)

_SESSION_COLS = ("id", "name", "status", "started_at", "ended_at", "cost_usd", "cwd", "model", "thread", "owner_kind", "owner_session",
                 "owner_entry", "closed_at", "closed_by_kind", "closed_by_session", "closed_by_entry", "closed_reason", "effort")
_RUN_COLS = ("id", "session_id", "n", "status", "started_at", "ended_at", "cost_usd", "turns", "result", "pid", "exit_code",
             "transcript", "by_kind", "by_session", "by_entry")


def _upsert(table: str, cols: tuple[str, ...]) -> str:
    marks = ",".join("?" * len(cols))
    sets = ",".join(f"{c}=excluded.{c}" for c in cols[1:])
    return f"INSERT INTO {table} ({','.join(cols)}) VALUES ({marks}) ON CONFLICT(id) DO UPDATE SET {sets}"


class SessionMessages:
    """The messages not yet read, on the ledger's connection: a message is added or delivered inside the same
    `store.transaction()` as the session and run it belongs to."""

    def __init__(self, db: sqlite3.Connection):
        self._db = db

    def add(self, m: Message) -> Message:
        """A message, `pending`, last in line for its session. Returns it with its `id`."""
        cur = self._db.execute("INSERT INTO messages (session_id, at, sender, body, state, run_id, delivered_at) VALUES (?,?,?,?,?,?,?)",
                               (m.session, m.at, m.sender, m.body, m.state, m.run, m.delivered_at))
        return Message(m.session, m.at, m.sender, m.body, m.state, cur.lastrowid, m.run, m.delivered_at)

    def all(self, session: str) -> list[Message]:
        return [_message(r) for r in self._db.execute("SELECT * FROM messages WHERE session_id=? ORDER BY id", (session,))]

    def pending(self, session: str) -> list[Message]:
        """What waits for a session, in the order it was told."""
        return [_message(r) for r in self._db.execute(
            "SELECT * FROM messages WHERE session_id=? AND state='pending' ORDER BY id", (session,))]

    def deliver(self, ids: Iterable[int], run: str, at: str) -> int:
        """These messages read by `run` at `at`: one batch. Only pending ones move. Returns the count."""
        ids = list(ids)
        if not ids:
            return 0
        marks = ",".join("?" * len(ids))
        return self._db.execute(f"UPDATE messages SET state='delivered', run_id=?, delivered_at=? WHERE state='pending' AND id IN ({marks})",
                                [run, at, *ids]).rowcount

    def undeliver(self, run: str) -> int:
        """The messages a run was to read, pending again (its launch failed)."""
        return self._db.execute("UPDATE messages SET state='pending', run_id='', delivered_at=NULL WHERE run_id=?", (run,)).rowcount

    def count_pending(self, session: str = "") -> int:
        if session:
            return self._db.execute("SELECT COUNT(*) FROM messages WHERE state='pending' AND session_id=?", (session,)).fetchone()[0]
        return self._db.execute("SELECT COUNT(*) FROM messages WHERE state='pending'").fetchone()[0]

    def waiting(self) -> list[SessionEntry]:
        """The sessions to wake: not closed, with a pending message and no live run (a held start has no run at all),
        oldest first."""
        return [_session(r) for r in self._db.execute(
            "SELECT s.* FROM sessions s WHERE s.closed_at IS NULL"
            " AND NOT EXISTS (SELECT 1 FROM runs r WHERE r.session_id=s.id AND r.status IN ('starting','running'))"
            " AND EXISTS (SELECT 1 FROM messages m WHERE m.session_id=s.id AND m.state='pending') ORDER BY s.started_at, s.id")]


class SqliteSessionStore:
    """The ledger's file. Explicit transactions (`transaction`), rows in and out as the domain's dataclasses."""

    def __init__(self, path: Path | str, migrations: tuple[str, ...] = MIGRATIONS):
        self._path = str(path)
        self._migrations = migrations
        self.migrated_from = 0   # the version the file was at when opened (0: a new file)
        if self._path != ":memory:":
            Path(self._path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(self._path, isolation_level=None, check_same_thread=False)
        if self._path != ":memory:":
            self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA busy_timeout=5000")
        self._db.execute("PRAGMA foreign_keys=ON")
        self._db.row_factory = sqlite3.Row
        self._migrate()
        self._messages = SessionMessages(self._db)

    def __del__(self) -> None:
        with contextlib.suppress(Exception):
            self._db.close()

    @property
    def version(self) -> int:
        """The schema version of the file: how many migrations it has had."""
        return self._db.execute("PRAGMA user_version").fetchone()[0]

    def _migrate(self) -> None:
        have = self.migrated_from = self.version
        if have > len(self._migrations):
            raise RuntimeError(f"{self._path}: ledger schema v{have}, this code reads up to v{len(self._migrations)}")
        for v in range(have, len(self._migrations)):
            try:
                self._db.executescript(f"BEGIN IMMEDIATE;{self._migrations[v]}PRAGMA user_version={v + 1};COMMIT;")
            except sqlite3.OperationalError:   # another process got there first: its migration stands
                with contextlib.suppress(sqlite3.OperationalError):
                    self._db.execute("ROLLBACK")
                if self.version <= v:
                    raise

    @property
    def messages(self) -> SessionMessages:
        return self._messages

    @contextlib.contextmanager
    def transaction(self) -> Iterator[None]:
        """One write transaction: everything inside is kept or nothing is (an exception rolls it back)."""
        self._db.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self._db.execute("ROLLBACK")
            raise
        self._db.execute("COMMIT")

    def save_session(self, s: SessionEntry) -> None:
        row = (s.id, s.name, s.status, s.started_at, s.ended_at, s.cost_usd, s.cwd, s.model, s.thread, s.owner.kind, s.owner.session,
               s.owner.entry, s.closed_at, s.closed_by.kind, s.closed_by.session, s.closed_by.entry, s.closed_reason, s.effort)
        self._db.execute(_upsert("sessions", _SESSION_COLS), row)

    def save_run(self, r: Run) -> None:
        row = (r.id, r.session, r.n, r.status, r.started_at, r.ended_at, r.cost_usd, r.turns, r.result, r.pid, r.exit_code,
               r.transcript, r.requested_by.kind, r.requested_by.session, r.requested_by.entry)
        self._db.execute(_upsert("runs", _RUN_COLS), row)

    def session(self, key: str) -> Optional[SessionEntry]:
        """One session by uuid, else by name (the live one, else the newest that carried it), else by a unique uuid prefix of
        `MIN_PREFIX` characters or more. None when nothing matches or the prefix is ambiguous."""
        row = self._db.execute("SELECT * FROM sessions WHERE id=?", (key,)).fetchone()
        if row is None and key:
            row = self._db.execute("SELECT * FROM sessions WHERE name=? ORDER BY closed_at IS NOT NULL, started_at DESC, id DESC LIMIT 1",
                                   (key,)).fetchone()
        if row is None and len(key) >= MIN_PREFIX:
            like = key.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            rows = self._db.execute("SELECT * FROM sessions WHERE id LIKE ? ESCAPE '\\' LIMIT 2", (like,)).fetchall()
            row = rows[0] if len(rows) == 1 else None
        return _session(row) if row else None

    def sessions(self, *, limit: int = 0, closed: Optional[bool] = None, **equals: str) -> list[SessionEntry]:
        """Sessions, newest first; each keyword (one of `FILTERS`) is an equality; `closed` True or False keeps only the closed or
        the open ones; `limit` caps the count (0: all)."""
        bad = [k for k in equals if k not in FILTERS]
        if bad:
            raise ValueError(f"filter: one of {'|'.join(FILTERS)}, not {bad[0]}")
        terms = [f"{k}=?" for k in equals]
        if closed is not None:
            terms.append("closed_at IS NOT NULL" if closed else "closed_at IS NULL")
        sql = "SELECT * FROM sessions" + (" WHERE " + " AND ".join(terms) if terms else "") + " ORDER BY started_at DESC, id DESC"
        args = list(equals.values())
        if limit:
            sql += " LIMIT ?"
            args.append(limit)
        return [_session(r) for r in self._db.execute(sql, args)]

    def runs(self, session: str = "", *, live: bool = False) -> list[Run]:
        """The runs of a session, oldest first; with no session and `live`, every live run of the ledger."""
        if live and not session:
            return [_run(r) for r in self._db.execute("SELECT * FROM runs WHERE status IN ('starting','running') ORDER BY started_at, id")]
        return [_run(r) for r in self._db.execute("SELECT * FROM runs WHERE session_id=? ORDER BY n", (session,))]

    def count_live_runs(self) -> int:
        return self._db.execute("SELECT COUNT(*) FROM runs WHERE status IN ('starting','running')").fetchone()[0]

    def log(self, e: Event) -> None:
        self._db.execute("INSERT INTO events (at, actor_kind, actor_session, actor_entry, verb, session_id, run_id, outcome, detail)"
                         " VALUES (?,?,?,?,?,?,?,?,?)",
                         (e.at, e.actor.kind, e.actor.session, e.actor.entry, e.verb, e.session, e.run, e.outcome, e.detail))

    def events(self, session: str, limit: int = 50) -> list[Event]:
        rows = self._db.execute("SELECT * FROM events WHERE session_id=? ORDER BY id DESC LIMIT ?", (session, limit)).fetchall()
        return [Event(r["at"], Caller(r["actor_kind"], r["actor_session"], r["actor_entry"]), r["verb"], r["session_id"], r["run_id"],
                      r["outcome"], r["detail"]) for r in reversed(rows)]


def _session(r: sqlite3.Row) -> SessionEntry:
    return SessionEntry(
        id=r["id"], name=r["name"], status=r["status"], started_at=r["started_at"], cwd=r["cwd"], model=r["model"],
        thread=r["thread"], owner=Caller(r["owner_kind"], r["owner_session"], r["owner_entry"]), ended_at=r["ended_at"],
        cost_usd=r["cost_usd"], closed_at=r["closed_at"],
        closed_by=Caller(r["closed_by_kind"], r["closed_by_session"], r["closed_by_entry"]), closed_reason=r["closed_reason"], effort=r["effort"])


def _run(r: sqlite3.Row) -> Run:
    return Run(id=r["id"], session=r["session_id"], n=r["n"], status=r["status"], started_at=r["started_at"],
               requested_by=Caller(r["by_kind"], r["by_session"], r["by_entry"]), ended_at=r["ended_at"], cost_usd=r["cost_usd"],
               turns=r["turns"], result=r["result"], pid=r["pid"], exit_code=r["exit_code"], transcript=r["transcript"])


def _message(r: sqlite3.Row) -> Message:
    return Message(session=r["session_id"], at=r["at"], sender=r["sender"], body=r["body"], state=r["state"], id=r["id"],
                   run=r["run_id"], delivered_at=r["delivered_at"])
