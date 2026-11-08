"""store: the Session brick's tables in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`).

`SqliteSessionStore` keeps `sessions`, `runs`, `events` (an append-only trail) and `messages` (what was told and no run has read
yet). The file's machinery (WAL, migrations, transactions, `:memory:` for a test) is the kernel's `Ledger`.

    store.session("card-12")                      # by uuid, name or a unique prefix of four characters or more
    store.sessions(closed=False, status="running")
    store.messages.add(Message(...)); store.messages.pending(sid)    # the queue, on the same connection and transactions"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from contextlib import AbstractContextManager

from debussy.kernel.caller import Caller
from debussy.kernel.sqlite import Ledger
from debussy.session.model import Event, Message, Run, SessionEntry

MIN_PREFIX = 4  # a session is addressed by a unique prefix of its uuid from this many characters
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

SCHEMA_V2 = "ALTER TABLE sessions ADD COLUMN effort TEXT NOT NULL DEFAULT '';"  # 2. the effort a session is started with

# 3. a title and a role; the owner, the closer, the requester, the actor and the sender by session id instead of name (a name is freed by
# closing and reused; an id never is). Only a name that resolves to exactly one session is rewritten; the others stay as they were.
SCHEMA_V3 = """
    ALTER TABLE sessions ADD COLUMN title TEXT NOT NULL DEFAULT '';
    ALTER TABLE sessions ADD COLUMN role TEXT NOT NULL DEFAULT '';
    UPDATE sessions SET owner_session = (SELECT n.id FROM sessions n WHERE n.name = sessions.owner_session)
      WHERE owner_kind = 'session' AND (SELECT COUNT(*) FROM sessions n WHERE n.name = sessions.owner_session) = 1;
    UPDATE sessions SET closed_by_session = (SELECT n.id FROM sessions n WHERE n.name = sessions.closed_by_session)
      WHERE closed_by_kind = 'session' AND (SELECT COUNT(*) FROM sessions n WHERE n.name = sessions.closed_by_session) = 1;
    UPDATE runs SET by_session = (SELECT n.id FROM sessions n WHERE n.name = runs.by_session)
      WHERE by_kind = 'session' AND (SELECT COUNT(*) FROM sessions n WHERE n.name = runs.by_session) = 1;
    UPDATE events SET actor_session = (SELECT n.id FROM sessions n WHERE n.name = events.actor_session)
      WHERE actor_kind = 'session' AND (SELECT COUNT(*) FROM sessions n WHERE n.name = events.actor_session) = 1;
    UPDATE messages SET sender = (SELECT n.id FROM sessions n WHERE n.name = messages.sender)
      WHERE sender NOT IN ('director', 'engine') AND (SELECT COUNT(*) FROM sessions n WHERE n.name = messages.sender) = 1;
"""

# The brick's part of the ledger's history: each constant is one entry of `debussy.schema.MIGRATIONS`. A change of these tables is a
# new constant here and a new entry at the end of that tuple, never an edit of an old one.

_SESSION_COLS = (
    "id",
    "name",
    "status",
    "started_at",
    "ended_at",
    "cost_usd",
    "cwd",
    "model",
    "thread",
    "owner_kind",
    "owner_session",
    "owner_entry",
    "closed_at",
    "closed_by_kind",
    "closed_by_session",
    "closed_by_entry",
    "closed_reason",
    "effort",
    "title",
    "role",
)
_RUN_COLS = (
    "id",
    "session_id",
    "n",
    "status",
    "started_at",
    "ended_at",
    "cost_usd",
    "turns",
    "result",
    "pid",
    "exit_code",
    "transcript",
    "by_kind",
    "by_session",
    "by_entry",
)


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
        cur = self._db.execute(
            "INSERT INTO messages (session_id, at, sender, body, state, run_id, delivered_at) VALUES (?,?,?,?,?,?,?)",
            (m.session, m.at, m.sender, m.body, m.state, m.run, m.delivered_at),
        )
        return Message(m.session, m.at, m.sender, m.body, m.state, cur.lastrowid, m.run, m.delivered_at)

    def all(self, session: str) -> list[Message]:
        return [_message(r) for r in self._db.execute("SELECT * FROM messages WHERE session_id=? ORDER BY id", (session,))]

    def pending(self, session: str) -> list[Message]:
        """What waits for a session, in the order it was told."""
        return [
            _message(r) for r in self._db.execute("SELECT * FROM messages WHERE session_id=? AND state='pending' ORDER BY id", (session,))
        ]

    def deliver(self, ids: Iterable[int], run: str, at: str) -> int:
        """These messages read by `run` at `at`: one batch. Only pending ones move. Returns the count."""
        ids = list(ids)
        if not ids:
            return 0
        marks = ",".join("?" * len(ids))
        return self._db.execute(
            f"UPDATE messages SET state='delivered', run_id=?, delivered_at=? WHERE state='pending' AND id IN ({marks})", [run, at, *ids]
        ).rowcount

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
        return [
            _session(r)
            for r in self._db.execute(
                "SELECT s.* FROM sessions s WHERE s.closed_at IS NULL"
                " AND NOT EXISTS (SELECT 1 FROM runs r WHERE r.session_id=s.id AND r.status IN ('starting','running'))"
                " AND EXISTS (SELECT 1 FROM messages m WHERE m.session_id=s.id AND m.state='pending') ORDER BY s.started_at, s.id"
            )
        ]


class SqliteSessionStore:
    """The Session brick's tables in the ledger (sessions, runs, events, messages), rows in and out as the brick's dataclasses. The
    ledger is shared by every brick (`debussy.schema.open_ledger`); this store writes only its own tables."""

    def __init__(self, ledger: Ledger):
        self._ledger = ledger
        self.db = ledger.db
        self._messages = SessionMessages(self.db)

    def transaction(self) -> AbstractContextManager[None]:
        """One write transaction on the ledger: kept whole, or not at all."""
        return self._ledger.transaction()

    @property
    def messages(self) -> SessionMessages:
        return self._messages

    def save_session(self, s: SessionEntry) -> None:
        row = (
            s.id,
            s.name,
            s.status,
            s.started_at,
            s.ended_at,
            s.cost_usd,
            s.cwd,
            s.model,
            s.thread,
            s.owner.kind,
            s.owner.session,
            s.owner.entry,
            s.closed_at,
            s.closed_by.kind,
            s.closed_by.session,
            s.closed_by.entry,
            s.closed_reason,
            s.effort,
            s.title,
            s.role,
        )
        self.db.execute(_upsert("sessions", _SESSION_COLS), row)

    def save_run(self, r: Run) -> None:
        row = (
            r.id,
            r.session,
            r.n,
            r.status,
            r.started_at,
            r.ended_at,
            r.cost_usd,
            r.turns,
            r.result,
            r.pid,
            r.exit_code,
            r.transcript,
            r.requested_by.kind,
            r.requested_by.session,
            r.requested_by.entry,
        )
        self.db.execute(_upsert("runs", _RUN_COLS), row)

    def session(self, key: str) -> SessionEntry | None:
        """One session by uuid, else by name (the live one, else the newest that carried it), else by a unique uuid prefix of
        `MIN_PREFIX` characters or more. None when nothing matches or the prefix is ambiguous."""
        row = self.db.execute("SELECT * FROM sessions WHERE id=?", (key,)).fetchone()
        if row is None and key:
            row = self.db.execute(
                "SELECT * FROM sessions WHERE name=? ORDER BY closed_at IS NOT NULL, started_at DESC, id DESC LIMIT 1", (key,)
            ).fetchone()
        if row is None and len(key) >= MIN_PREFIX:
            like = key.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            rows = self.db.execute("SELECT * FROM sessions WHERE id LIKE ? ESCAPE '\\' LIMIT 2", (like,)).fetchall()
            row = rows[0] if len(rows) == 1 else None
        return _session(row) if row else None

    def by_id(self, ident: str) -> SessionEntry | None:
        """One session by its exact uuid, never by name or prefix (a link points to an id)."""
        row = self.db.execute("SELECT * FROM sessions WHERE id=?", (ident,)).fetchone()
        return _session(row) if row else None

    def names(self, ids: Iterable[str]) -> dict[str, str]:
        """The name of each of these session ids that exists (the others are left out)."""
        rows = self.db.execute(
            "SELECT id, name FROM sessions WHERE id IN (SELECT value FROM json_each(?))", (json.dumps(sorted(set(ids))),)
        )
        return {r["id"]: r["name"] for r in rows}

    def family(self, root: str, limit: int) -> tuple[list[SessionEntry], list[Run], list[Message]]:
        """The sessions below `root` (itself included, those whose owner is a session, recursively), at most `limit` of them, the
        nearest first; and their runs (by number) and every message told to one of them (in the ledger's order). One recursive
        query, three reads, no write."""
        found = [
            _session(r)
            for r in self.db.execute(
                "WITH RECURSIVE t(id, depth) AS (SELECT id, 0 FROM sessions WHERE id=?"
                " UNION SELECT s.id, t.depth+1 FROM sessions s JOIN t ON s.owner_kind='session' AND s.owner_session=t.id WHERE t.depth < 64)"
                " SELECT s.* FROM t JOIN sessions s ON s.id=t.id ORDER BY t.depth, s.started_at, s.id LIMIT ?",
                (root, limit),
            )
        ]
        ids = json.dumps([s.id for s in found])
        runs = [
            _run(r)
            for r in self.db.execute(
                "SELECT * FROM runs WHERE session_id IN (SELECT value FROM json_each(?)) ORDER BY session_id, n", (ids,)
            )
        ]
        msgs = [
            _message(r)
            for r in self.db.execute("SELECT * FROM messages WHERE session_id IN (SELECT value FROM json_each(?)) ORDER BY id", (ids,))
        ]
        return found, runs, msgs

    def sessions(self, *, limit: int = 0, closed: bool | None = None, **equals: str) -> list[SessionEntry]:
        """Sessions, newest first; each keyword (one of `FILTERS`) is an equality; `closed` True or False keeps only the closed or
        the open ones; `limit` caps the count (0: all)."""
        bad = [k for k in equals if k not in FILTERS]
        if bad:
            raise ValueError(f"filter: one of {'|'.join(FILTERS)}, not {bad[0]}")
        terms = [f"{k}=?" for k in equals]
        if closed is not None:
            terms.append("closed_at IS NOT NULL" if closed else "closed_at IS NULL")
        sql = "SELECT * FROM sessions" + (" WHERE " + " AND ".join(terms) if terms else "") + " ORDER BY started_at DESC, id DESC"
        args: list[object] = list(equals.values())
        if limit:
            sql += " LIMIT ?"
            args.append(limit)
        return [_session(r) for r in self.db.execute(sql, args)]

    def runs(self, session: str = "", *, live: bool = False) -> list[Run]:
        """The runs of a session, oldest first; with no session and `live`, every live run of the ledger."""
        if live and not session:
            return [_run(r) for r in self.db.execute("SELECT * FROM runs WHERE status IN ('starting','running') ORDER BY started_at, id")]
        return [_run(r) for r in self.db.execute("SELECT * FROM runs WHERE session_id=? ORDER BY n", (session,))]

    def count_live_runs(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM runs WHERE status IN ('starting','running')").fetchone()[0]

    def log(self, e: Event) -> None:
        self.db.execute(
            "INSERT INTO events (at, actor_kind, actor_session, actor_entry, verb, session_id, run_id, outcome, detail)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (e.at, e.actor.kind, e.actor.session, e.actor.entry, e.verb, e.session, e.run, e.outcome, e.detail),
        )

    def events(self, session: str, limit: int = 50) -> list[Event]:
        rows = self.db.execute("SELECT * FROM events WHERE session_id=? ORDER BY id DESC LIMIT ?", (session, limit)).fetchall()
        return [
            Event(
                r["at"],
                Caller(r["actor_kind"], r["actor_session"], r["actor_entry"]),
                r["verb"],
                r["session_id"],
                r["run_id"],
                r["outcome"],
                r["detail"],
            )
            for r in reversed(rows)
        ]


def _session(r: sqlite3.Row) -> SessionEntry:
    return SessionEntry(
        id=r["id"],
        name=r["name"],
        status=r["status"],
        started_at=r["started_at"],
        cwd=r["cwd"],
        model=r["model"],
        thread=r["thread"],
        owner=Caller(r["owner_kind"], r["owner_session"], r["owner_entry"]),
        ended_at=r["ended_at"],
        cost_usd=r["cost_usd"],
        closed_at=r["closed_at"],
        closed_by=Caller(r["closed_by_kind"], r["closed_by_session"], r["closed_by_entry"]),
        closed_reason=r["closed_reason"],
        effort=r["effort"],
        title=r["title"],
        role=r["role"],
    )


def _run(r: sqlite3.Row) -> Run:
    return Run(
        id=r["id"],
        session=r["session_id"],
        n=r["n"],
        status=r["status"],
        started_at=r["started_at"],
        requested_by=Caller(r["by_kind"], r["by_session"], r["by_entry"]),
        ended_at=r["ended_at"],
        cost_usd=r["cost_usd"],
        turns=r["turns"],
        result=r["result"],
        pid=r["pid"],
        exit_code=r["exit_code"],
        transcript=r["transcript"],
    )


def _message(r: sqlite3.Row) -> Message:
    return Message(
        session=r["session_id"],
        at=r["at"],
        sender=r["sender"],
        body=r["body"],
        state=r["state"],
        id=r["id"],
        run=r["run_id"],
        delivered_at=r["delivered_at"],
    )
