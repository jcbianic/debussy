"""session_store: the session ledger's rows in one SQLite file (ADR 0012 D3, ADR 0013 D5).

`SqliteSessionStore` keeps `sessions`, `runs`, `events` (an append-only trail) and `messages` (what was told and no run has read
yet), in WAL mode with a busy timeout. The schema is numbered by `PRAGMA user_version` (`SCHEMA_VERSION`): a file of another
version (the v1 ledger) is never opened half-compatible; a writer moves it aside as `<file>.v<version>-<n>` and starts a fresh
one, a reader sees an empty ledger. A path of `:memory:` is a private database for a test. `readonly=True` opens the file
`mode=ro`: its verbs that write then raise. Only the session module (`service.sessions`, through `service._session_core`) writes; every other reader opens read-only.

    store.session("card-12")                      # by uuid, name or a unique prefix of four characters or more
    store.sessions(cwd="/w", closed=False, limit=5)
    store.messages.add(Message(...)); store.messages.pending(sid)    # the message queue, on the same connection and transactions"""
from __future__ import annotations

import contextlib
import json
import sqlite3
from pathlib import Path
from typing import Iterable, Iterator, Optional

from debussy.domain.session_ledger import Caller, Event, Message, Run, SessionEntry

SCHEMA_VERSION = 2

SCHEMA = """
    CREATE TABLE sessions (
      id TEXT PRIMARY KEY, name TEXT NOT NULL DEFAULT '', role TEXT NOT NULL, kind TEXT NOT NULL, backend TEXT NOT NULL,
      status TEXT NOT NULL, started_at TEXT NOT NULL, ended_at TEXT, cost_usd REAL NOT NULL DEFAULT 0, budget_usd REAL, alert_usd REAL,
      requester_kind TEXT NOT NULL, requester_session TEXT NOT NULL DEFAULT '', requester_role TEXT NOT NULL DEFAULT '',
      requester_entry TEXT NOT NULL DEFAULT '', cwd TEXT NOT NULL DEFAULT '', model TEXT NOT NULL DEFAULT '',
      title TEXT NOT NULL DEFAULT '', context TEXT NOT NULL DEFAULT '', board TEXT NOT NULL DEFAULT '',
      release TEXT NOT NULL DEFAULT '', dept TEXT NOT NULL DEFAULT '', thread TEXT NOT NULL DEFAULT '', items TEXT NOT NULL DEFAULT '[]',
      model_role TEXT NOT NULL DEFAULT '', effort TEXT NOT NULL DEFAULT '', tools TEXT, permissions TEXT NOT NULL DEFAULT '{}',
      worker INTEGER NOT NULL DEFAULT 0, cloud_url TEXT NOT NULL DEFAULT '', branch TEXT NOT NULL DEFAULT '',
      closed_at TEXT, closed_by_kind TEXT NOT NULL DEFAULT 'unknown', closed_by_session TEXT NOT NULL DEFAULT '',
      closed_by_role TEXT NOT NULL DEFAULT '', closed_by_entry TEXT NOT NULL DEFAULT '',
      closed_reason TEXT NOT NULL DEFAULT '', closed_note TEXT NOT NULL DEFAULT '');
    CREATE INDEX sessions_status ON sessions(status, started_at);
    CREATE INDEX sessions_requester ON sessions(requester_session);
    CREATE INDEX sessions_cwd ON sessions(cwd);
    CREATE INDEX sessions_name ON sessions(name);
    CREATE UNIQUE INDEX sessions_live_name ON sessions(name) WHERE closed_at IS NULL AND name <> '';
    CREATE TABLE runs (
      id TEXT PRIMARY KEY, session_id TEXT NOT NULL REFERENCES sessions(id), n INTEGER NOT NULL, status TEXT NOT NULL,
      started_at TEXT NOT NULL, ended_at TEXT, cost_usd REAL, turns INTEGER, result TEXT NOT NULL DEFAULT '', pid INTEGER,
      transcript TEXT, resumed_from TEXT NOT NULL DEFAULT '',
      by_kind TEXT NOT NULL, by_session TEXT NOT NULL DEFAULT '', by_role TEXT NOT NULL DEFAULT '', by_entry TEXT NOT NULL DEFAULT '',
      exit_code INTEGER, usage TEXT NOT NULL DEFAULT '{}', context_tokens INTEGER, context_window INTEGER,
      model_id TEXT NOT NULL DEFAULT '', budget_exceeded REAL, budget_alert REAL, lost_cause TEXT NOT NULL DEFAULT '',
      pid_started REAL, UNIQUE (session_id, n));
    CREATE TABLE events (
      id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, actor_kind TEXT NOT NULL, actor_session TEXT NOT NULL DEFAULT '',
      actor_role TEXT NOT NULL DEFAULT '', actor_entry TEXT NOT NULL DEFAULT '', verb TEXT NOT NULL,
      session_id TEXT NOT NULL DEFAULT '', run_id TEXT NOT NULL DEFAULT '', outcome TEXT NOT NULL DEFAULT 'ok',
      detail TEXT NOT NULL DEFAULT '');
    CREATE INDEX events_session ON events(session_id, id);
    CREATE TABLE messages (
      id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL REFERENCES sessions(id), at TEXT NOT NULL,
      sender TEXT NOT NULL, body TEXT NOT NULL, awaited INTEGER NOT NULL DEFAULT 1,
      state TEXT NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'delivered')),
      run_id TEXT NOT NULL DEFAULT '', delivered_at TEXT);
    CREATE INDEX messages_pending ON messages(state, session_id, id);
"""

FILTERS = ("status", "role", "kind", "backend", "requester_session", "requester_kind", "context", "board", "release", "dept",
           "thread", "name", "cwd")

_SESSION_COLS = ("id", "name", "role", "kind", "backend", "status", "started_at", "ended_at", "cost_usd", "budget_usd", "alert_usd",
                 "requester_kind", "requester_session", "requester_role", "requester_entry", "cwd", "model", "title", "context",
                 "board", "release", "dept", "thread", "items", "model_role", "effort", "tools", "permissions", "worker",
                 "cloud_url", "branch", "closed_at", "closed_by_kind", "closed_by_session", "closed_by_role", "closed_by_entry",
                 "closed_reason", "closed_note")
_RUN_COLS = ("id", "session_id", "n", "status", "started_at", "ended_at", "cost_usd", "turns", "result", "pid", "transcript",
             "resumed_from", "by_kind", "by_session", "by_role", "by_entry", "exit_code", "usage", "context_tokens",
             "context_window", "model_id", "budget_exceeded", "budget_alert", "lost_cause", "pid_started")
MIN_PREFIX = 4   # a session is addressed by a unique prefix of its uuid from this many characters


def _upsert(table: str, cols: tuple[str, ...]) -> str:
    marks = ",".join("?" * len(cols))
    sets = ",".join(f"{c}=excluded.{c}" for c in cols[1:])
    return f"INSERT INTO {table} ({','.join(cols)}) VALUES ({marks}) ON CONFLICT(id) DO UPDATE SET {sets}"


def _version_of(path: str) -> int:
    """`PRAGMA user_version` of a file, read on a connection of its own that is closed before it returns."""
    db = sqlite3.connect(path, isolation_level=None)
    try:
        return db.execute("PRAGMA user_version").fetchone()[0]
    finally:
        db.close()


def _move_aside(path: str, version: int) -> None:
    """A ledger file of another version, renamed `<file>.v<version>-<n>` (n: the first free one) with its WAL leftovers removed."""
    n = 1
    while Path(f"{path}.v{version}-{n}").exists():
        n += 1
    with contextlib.suppress(FileNotFoundError):   # another process moved it first: its move stands
        Path(path).rename(f"{path}.v{version}-{n}")
    for suffix in ("-wal", "-shm"):
        with contextlib.suppress(FileNotFoundError):
            Path(path + suffix).unlink()


class SessionMessages:
    """The messages not yet read (ADR 0013 D5), in the ledger's connection: `store.messages` hands it out, so a message is added or
    delivered inside the same `store.transaction()` as the session and run it belongs to. `db` is that connection (row factory
    `sqlite3.Row`), shared on purpose: the store builds this class, no one else should."""

    def __init__(self, db: sqlite3.Connection):
        self._db = db

    def add(self, m: Message) -> Message:
        """A message, `pending`, last in line for its session. Returns it with its `id`."""
        cur = self._db.execute("INSERT INTO messages (session_id, at, sender, body, awaited, state, run_id, delivered_at)"
                               " VALUES (?,?,?,?,?,?,?,?)",
                               (m.session, m.at, m.sender, m.body, int(m.awaited), m.state, m.run, m.delivered_at))
        return Message(m.session, m.at, m.sender, m.body, m.awaited, m.state, cur.lastrowid, m.run, m.delivered_at)

    def pending(self, session: str) -> list[Message]:
        """What waits for a session, in the order it was told."""
        return [_message(r) for r in self._db.execute(
            "SELECT * FROM messages WHERE session_id=? AND state='pending' ORDER BY id", (session,))]

    def all(self, session: str) -> list[Message]:
        """Every message of a session, pending and delivered, oldest first."""
        return [_message(r) for r in self._db.execute("SELECT * FROM messages WHERE session_id=? ORDER BY id", (session,))]

    def deliver(self, ids: Iterable[int], run: str, at: str) -> int:
        """These messages read by `run` at `at`: one batch. Only pending ones move (a message is delivered once). Returns the count."""
        ids = list(ids)
        if not ids:
            return 0
        marks = ",".join("?" * len(ids))
        return self._db.execute(f"UPDATE messages SET state='delivered', run_id=?, delivered_at=? WHERE state='pending' AND id IN ({marks})",
                                [run, at, *ids]).rowcount

    def count_pending(self, session: str = "") -> int:
        """How many messages wait, for one session or (no argument) for all."""
        if session:
            return self._db.execute("SELECT COUNT(*) FROM messages WHERE state='pending' AND session_id=?", (session,)).fetchone()[0]
        return self._db.execute("SELECT COUNT(*) FROM messages WHERE state='pending'").fetchone()[0]

    def held(self) -> list[SessionEntry]:
        """The held starts: sessions with no run yet and a pending message, not closed, oldest first."""
        return [_session(r) for r in self._db.execute(
            "SELECT s.* FROM sessions s WHERE s.closed_at IS NULL AND NOT EXISTS (SELECT 1 FROM runs r WHERE r.session_id=s.id)"
            " AND EXISTS (SELECT 1 FROM messages m WHERE m.session_id=s.id AND m.state='pending') ORDER BY s.started_at, s.id")]


class SqliteSessionStore:
    """The ledger's file. Explicit transactions (`transaction`), rows in and out as the domain's dataclasses."""

    def __init__(self, path: Path | str, *, readonly: bool = False):
        self._path = str(path)
        memory = self._path == ":memory:"
        empty = readonly and not memory and not Path(self._path).exists()
        if readonly and not memory and not empty and _version_of(self._path) != SCHEMA_VERSION:
            empty = True   # another version's file: a reader sees an empty ledger, the next writer moves the file aside
        if empty:   # nothing usable was ever written: an empty ledger, in memory, that takes no write
            self._db = sqlite3.connect(":memory:", isolation_level=None)
        elif readonly:
            self._db = sqlite3.connect(f"file:{self._path}?mode=ro", uri=True, isolation_level=None)
        else:
            if not memory:
                Path(self._path).parent.mkdir(parents=True, exist_ok=True)
                if Path(self._path).exists() and (have := _version_of(self._path)) not in (0, SCHEMA_VERSION):
                    _move_aside(self._path, have)
            self._db = sqlite3.connect(self._path, isolation_level=None)
            self._db.execute("PRAGMA busy_timeout=5000")   # before the first lock: the switch to WAL takes one
            self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA busy_timeout=5000")
        self._db.execute("PRAGMA foreign_keys=ON")
        self._db.row_factory = sqlite3.Row
        if not readonly or empty:
            self._migrate()
        if empty:
            self._db.execute("PRAGMA query_only=ON")
        self._messages = SessionMessages(self._db)

    def __del__(self) -> None:   # a connection left open warns on stderr: close it with its owner
        with contextlib.suppress(Exception):
            self._db.close()

    def _migrate(self) -> None:
        if self._db.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION:
            return
        try:
            self._db.executescript("BEGIN IMMEDIATE;" + SCHEMA + f"PRAGMA user_version={SCHEMA_VERSION};COMMIT;")
        except sqlite3.OperationalError:   # another process opening the new file got there first: its schema stands
            with contextlib.suppress(sqlite3.OperationalError):
                self._db.execute("ROLLBACK")
            if self._db.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
                raise

    @property
    def messages(self) -> SessionMessages:
        """The message queue, on this store's connection and transactions."""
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
        row = (s.id, s.name, s.role, s.kind, s.backend, s.status, s.started_at, s.ended_at, s.cost_usd, s.budget_usd, s.alert_usd,
               s.requester.kind, s.requester.session, s.requester.role, s.requester.entry, s.cwd, s.model, s.title, s.context,
               s.board, s.release, s.dept, s.thread, json.dumps(list(s.items)), s.model_role, s.effort,
               None if s.tools is None else json.dumps(list(s.tools)), json.dumps(s.permissions), int(s.worker), s.cloud_url,
               s.branch, s.closed_at, s.closed_by.kind, s.closed_by.session, s.closed_by.role, s.closed_by.entry,
               s.closed_reason, s.closed_note)
        self._db.execute(_upsert("sessions", _SESSION_COLS), row)

    def save_run(self, r: Run) -> None:
        row = (r.id, r.session, r.n, r.status, r.started_at, r.ended_at, r.cost_usd, r.turns, r.result, r.pid, r.transcript,
               r.resumed_from, r.requested_by.kind, r.requested_by.session, r.requested_by.role, r.requested_by.entry,
               r.exit_code, json.dumps(r.usage), r.context_tokens, r.context_window, r.model_id, r.budget_exceeded,
               r.budget_alert, r.lost_cause, r.pid_started)
        self._db.execute(_upsert("runs", _RUN_COLS), row)

    def session(self, key: str) -> Optional[SessionEntry]:
        """One session by uuid, else by name (the newest that carries it), else by a unique uuid prefix of `MIN_PREFIX`
        characters or more. None when nothing matches or the prefix is ambiguous."""
        row = self._db.execute("SELECT * FROM sessions WHERE id=?", (key,)).fetchone()
        if row is None and key:
            row = self._db.execute("SELECT * FROM sessions WHERE name=? ORDER BY started_at DESC, id DESC LIMIT 1", (key,)).fetchone()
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
        budget_usd=r["budget_usd"], alert_usd=r["alert_usd"], name=r["name"], model_role=r["model_role"], effort=r["effort"],
        tools=None if r["tools"] is None else tuple(json.loads(r["tools"])), permissions=json.loads(r["permissions"]),
        worker=bool(r["worker"]), cloud_url=r["cloud_url"], branch=r["branch"], closed_at=r["closed_at"],
        closed_by=Caller(r["closed_by_kind"], r["closed_by_session"], r["closed_by_role"], r["closed_by_entry"]),
        closed_reason=r["closed_reason"], closed_note=r["closed_note"])


def _run(r: sqlite3.Row) -> Run:
    return Run(id=r["id"], session=r["session_id"], n=r["n"], status=r["status"], started_at=r["started_at"],
               requested_by=Caller(r["by_kind"], r["by_session"], r["by_role"], r["by_entry"]), ended_at=r["ended_at"],
               cost_usd=r["cost_usd"], turns=r["turns"], result=r["result"], pid=r["pid"], transcript=r["transcript"],
               resumed_from=r["resumed_from"], exit_code=r["exit_code"], usage=json.loads(r["usage"]),
               context_tokens=r["context_tokens"], context_window=r["context_window"], model_id=r["model_id"],
               budget_exceeded=r["budget_exceeded"], budget_alert=r["budget_alert"], lost_cause=r["lost_cause"],
               pid_started=r["pid_started"])


def _message(r: sqlite3.Row) -> Message:
    return Message(session=r["session_id"], at=r["at"], sender=r["sender"], body=r["body"], awaited=bool(r["awaited"]),
                   state=r["state"], id=r["id"], run=r["run_id"], delivered_at=r["delivered_at"])
