"""session_store: the session ledger's rows in one SQLite file (ADR 0012 D3).

`SqliteSessionStore` keeps three tables, `sessions`, `runs` and `events` (an append-only trail), in WAL mode with a busy timeout,
the schema numbered by `PRAGMA user_version`. A path of `:memory:` is a private database for a test. `readonly=True` opens the file
`mode=ro`: its verbs that write then raise. Only `service.session_ledger` writes; every other reader opens read-only."""
from __future__ import annotations

import contextlib
import json
import sqlite3
from pathlib import Path
from typing import Iterator, Optional

from guildery.domain.session_ledger import Caller, Event, Run, SessionEntry

MIGRATIONS = (
    """
    CREATE TABLE sessions (
      id TEXT PRIMARY KEY, role TEXT NOT NULL, kind TEXT NOT NULL, backend TEXT NOT NULL, status TEXT NOT NULL,
      started_at TEXT NOT NULL, ended_at TEXT, cost_usd REAL NOT NULL DEFAULT 0, budget_usd REAL, alert_usd REAL,
      requester_kind TEXT NOT NULL, requester_session TEXT NOT NULL DEFAULT '', requester_role TEXT NOT NULL DEFAULT '',
      requester_entry TEXT NOT NULL DEFAULT '', cwd TEXT NOT NULL DEFAULT '', model TEXT NOT NULL DEFAULT '',
      title TEXT NOT NULL DEFAULT '', context TEXT NOT NULL DEFAULT '', board TEXT NOT NULL DEFAULT '',
      release TEXT NOT NULL DEFAULT '', dept TEXT NOT NULL DEFAULT '', thread TEXT NOT NULL DEFAULT '', items TEXT NOT NULL DEFAULT '[]');
    CREATE INDEX sessions_status ON sessions(status, started_at);
    CREATE INDEX sessions_requester ON sessions(requester_session);
    CREATE TABLE runs (
      id TEXT PRIMARY KEY, session_id TEXT NOT NULL REFERENCES sessions(id), n INTEGER NOT NULL, status TEXT NOT NULL,
      started_at TEXT NOT NULL, ended_at TEXT, cost_usd REAL, turns INTEGER, result TEXT NOT NULL DEFAULT '', pid INTEGER,
      transcript TEXT, resumed_from TEXT NOT NULL DEFAULT '',
      by_kind TEXT NOT NULL, by_session TEXT NOT NULL DEFAULT '', by_role TEXT NOT NULL DEFAULT '', by_entry TEXT NOT NULL DEFAULT '',
      UNIQUE (session_id, n));
    CREATE TABLE events (
      id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, actor_kind TEXT NOT NULL, actor_session TEXT NOT NULL DEFAULT '',
      actor_role TEXT NOT NULL DEFAULT '', actor_entry TEXT NOT NULL DEFAULT '', verb TEXT NOT NULL,
      session_id TEXT NOT NULL DEFAULT '', run_id TEXT NOT NULL DEFAULT '', outcome TEXT NOT NULL DEFAULT 'ok',
      detail TEXT NOT NULL DEFAULT '');
    CREATE INDEX events_session ON events(session_id, id);
    """,
)

FILTERS = ("status", "role", "kind", "backend", "requester_session", "requester_kind", "context", "board", "release", "dept", "thread")

_SESSION_COLS = ("id", "role", "kind", "backend", "status", "started_at", "ended_at", "cost_usd", "budget_usd", "alert_usd",
                 "requester_kind", "requester_session", "requester_role", "requester_entry", "cwd", "model", "title", "context",
                 "board", "release", "dept", "thread", "items")
_RUN_COLS = ("id", "session_id", "n", "status", "started_at", "ended_at", "cost_usd", "turns", "result", "pid", "transcript",
             "resumed_from", "by_kind", "by_session", "by_role", "by_entry")


def _upsert(table: str, cols: tuple[str, ...]) -> str:
    marks = ",".join("?" * len(cols))
    sets = ",".join(f"{c}=excluded.{c}" for c in cols[1:])
    return f"INSERT INTO {table} ({','.join(cols)}) VALUES ({marks}) ON CONFLICT(id) DO UPDATE SET {sets}"


class SqliteSessionStore:
    """The ledger's file. Explicit transactions (`transaction`), rows in and out as the domain's dataclasses."""

    def __init__(self, path: Path | str, *, readonly: bool = False):
        self._path = str(path)
        absent = readonly and self._path != ":memory:" and not Path(self._path).exists()
        if absent:   # nothing was ever written: an empty ledger, in memory, that takes no write
            self._db = sqlite3.connect(":memory:", isolation_level=None)
        elif readonly:
            self._db = sqlite3.connect(f"file:{self._path}?mode=ro", uri=True, isolation_level=None)
        else:
            if self._path != ":memory:":
                Path(self._path).parent.mkdir(parents=True, exist_ok=True)
            self._db = sqlite3.connect(self._path, isolation_level=None)
            self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA busy_timeout=5000")
        self._db.execute("PRAGMA foreign_keys=ON")
        self._db.row_factory = sqlite3.Row
        if not readonly or absent:
            self._migrate()
        if absent:
            self._db.execute("PRAGMA query_only=ON")

    def __del__(self) -> None:   # a connection left open warns on stderr: close it with its owner
        with contextlib.suppress(Exception):
            self._db.close()

    def _migrate(self) -> None:
        have = self._db.execute("PRAGMA user_version").fetchone()[0]
        for n, script in enumerate(MIGRATIONS[have:], start=have + 1):
            try:
                self._db.executescript("BEGIN IMMEDIATE;" + script + f"PRAGMA user_version={n};COMMIT;")
            except sqlite3.OperationalError:   # another process opening the new file got there first: its migration stands
                with contextlib.suppress(sqlite3.OperationalError):
                    self._db.execute("ROLLBACK")
                if self._db.execute("PRAGMA user_version").fetchone()[0] < n:
                    raise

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
        row = (s.id, s.role, s.kind, s.backend, s.status, s.started_at, s.ended_at, s.cost_usd, s.budget_usd, s.alert_usd,
               s.requester.kind, s.requester.session, s.requester.role, s.requester.entry, s.cwd, s.model, s.title, s.context,
               s.board, s.release, s.dept, s.thread, json.dumps(list(s.items)))
        self._db.execute(_upsert("sessions", _SESSION_COLS), row)

    def save_run(self, r: Run) -> None:
        row = (r.id, r.session, r.n, r.status, r.started_at, r.ended_at, r.cost_usd, r.turns, r.result, r.pid, r.transcript,
               r.resumed_from, r.requested_by.kind, r.requested_by.session, r.requested_by.role, r.requested_by.entry)
        self._db.execute(_upsert("runs", _RUN_COLS), row)

    def session(self, id: str) -> Optional[SessionEntry]:
        row = self._db.execute("SELECT * FROM sessions WHERE id=?", (id,)).fetchone()
        return _session(row) if row else None

    def sessions(self, *, limit: int = 0, **equals: str) -> list[SessionEntry]:
        """Sessions, newest first; each keyword (one of `FILTERS`) is an equality."""
        bad = [k for k in equals if k not in FILTERS]
        if bad:
            raise ValueError(f"filter: one of {'|'.join(FILTERS)}, not {bad[0]}")
        where = " AND ".join(f"{k}=?" for k in equals)
        sql = "SELECT * FROM sessions" + (f" WHERE {where}" if where else "") + " ORDER BY started_at DESC, id DESC"
        args = list(equals.values())
        if limit:
            sql += " LIMIT ?"
            args.append(limit)
        return [_session(r) for r in self._db.execute(sql, args)]

    def runs(self, session: str = "", *, id: str = "") -> list[Run]:
        """The runs of a session, oldest first; or, with `id`, the one run of that id (a list of zero or one)."""
        if id:
            return [_run(r) for r in self._db.execute("SELECT * FROM runs WHERE id=?", (id,))]
        return [_run(r) for r in self._db.execute("SELECT * FROM runs WHERE session_id=? ORDER BY n", (session,))]

    def log(self, e: Event) -> None:
        self._db.execute("INSERT INTO events (at, actor_kind, actor_session, actor_role, actor_entry, verb, session_id, run_id, outcome, detail)"
                         " VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (e.at, e.actor.kind, e.actor.session, e.actor.role, e.actor.entry, e.verb, e.session, e.run, e.outcome, e.detail))


def _session(r: sqlite3.Row) -> SessionEntry:
    return SessionEntry(
        id=r["id"], role=r["role"], kind=r["kind"], backend=r["backend"], status=r["status"], started_at=r["started_at"],
        requester=Caller(r["requester_kind"], r["requester_session"], r["requester_role"], r["requester_entry"]),
        cwd=r["cwd"], model=r["model"], title=r["title"], context=r["context"], board=r["board"], release=r["release"],
        dept=r["dept"], thread=r["thread"], items=tuple(json.loads(r["items"])), ended_at=r["ended_at"], cost_usd=r["cost_usd"],
        budget_usd=r["budget_usd"], alert_usd=r["alert_usd"])


def _run(r: sqlite3.Row) -> Run:
    return Run(id=r["id"], session=r["session_id"], n=r["n"], status=r["status"], started_at=r["started_at"],
               requested_by=Caller(r["by_kind"], r["by_session"], r["by_role"], r["by_entry"]), ended_at=r["ended_at"],
               cost_usd=r["cost_usd"], turns=r["turns"], result=r["result"], pid=r["pid"], transcript=r["transcript"],
               resumed_from=r["resumed_from"])
