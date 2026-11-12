"""store: the Session brick's tables in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`), rows in and out as the
brick's dataclasses. It writes only its own tables: `sessions`, `runs`, `messages` (what was told, read or not) and `events` (the
append-only trail). The file's machinery (WAL, migrations, transactions, `:memory:` for a test) is the kernel's `Ledger`.

    store.session("lead")                     # by uuid, by name (the one not archived, else the newest), by a unique prefix (4+)
    store.listed(owner=Owner("ticket", "12")) # what a read shows: entries with their counts and the names behind owner and requester"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from contextlib import AbstractContextManager
from dataclasses import fields, replace
from typing import TYPE_CHECKING, Any, cast

from debussy.kernel.caller import Caller
from debussy.kernel.sqlite import Ledger
from debussy.session.model import Event, Listed, Message, ModelUsage, Owner, Period, Run, SessionEntry

if TYPE_CHECKING:
    from _typeshed import DataclassInstance

MIN_PREFIX = 4  # a session is addressed by a unique prefix of its uuid from this many characters

# The brick's part of the ledger's history: each constant is one entry of `debussy.schema.MIGRATIONS`. A change of these tables is a
# new constant here and a new entry at the end of that tuple, never an edit of an old one.
SCHEMA_V1 = """
    CREATE TABLE sessions (
      id TEXT PRIMARY KEY, name TEXT NOT NULL, started_at TEXT NOT NULL,
      owner_kind TEXT NOT NULL CHECK (owner_kind IN ('director', 'session', 'card', 'board', 'external')),
      owner_ref TEXT NOT NULL DEFAULT '',
      requester_kind TEXT NOT NULL CHECK (requester_kind IN ('director', 'session', 'engine')),
      requester_ref TEXT NOT NULL DEFAULT '',
      status TEXT NOT NULL CHECK (status IN ('held', 'starting', 'running', 'done', 'failed', 'stopped', 'lost')),
      cwd TEXT NOT NULL DEFAULT '', model TEXT NOT NULL DEFAULT '',
      effort TEXT NOT NULL DEFAULT '' CHECK (effort IN ('', 'low', 'medium', 'high', 'xhigh', 'max')),
      role TEXT NOT NULL DEFAULT '', thread TEXT NOT NULL DEFAULT '',
      ended_at TEXT, cost_usd REAL NOT NULL DEFAULT 0, archived_at TEXT, archived_reason TEXT NOT NULL DEFAULT '');
    CREATE UNIQUE INDEX sessions_live_name ON sessions(name) WHERE archived_at IS NULL;
    CREATE INDEX sessions_name ON sessions(name);
    CREATE INDEX sessions_owner ON sessions(owner_kind, owner_ref);
    CREATE TABLE runs (
      id TEXT PRIMARY KEY, session_id TEXT NOT NULL REFERENCES sessions(id), n INTEGER NOT NULL,
      status TEXT NOT NULL CHECK (status IN ('starting', 'running', 'done', 'failed', 'stopped', 'lost')),
      started_at TEXT NOT NULL, ended_at TEXT, cost_usd REAL, turns INTEGER, result TEXT NOT NULL DEFAULT '', pid INTEGER,
      exit_code INTEGER, transcript TEXT, stop_reason TEXT NOT NULL DEFAULT '',
      by_kind TEXT NOT NULL CHECK (by_kind IN ('director', 'session', 'engine')), by_ref TEXT NOT NULL DEFAULT '',
      UNIQUE (session_id, n));
    CREATE TABLE messages (
      id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL REFERENCES sessions(id), at TEXT NOT NULL,
      sender TEXT NOT NULL, body TEXT NOT NULL,
      state TEXT NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'delivered')),
      run_id TEXT NOT NULL DEFAULT '', delivered_at TEXT);
    CREATE INDEX messages_pending ON messages(state, session_id, id);
    CREATE TABLE events (
      id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL,
      actor_kind TEXT NOT NULL CHECK (actor_kind IN ('director', 'session', 'engine')), actor_ref TEXT NOT NULL DEFAULT '',
      verb TEXT NOT NULL, session_id TEXT NOT NULL DEFAULT '', run_id TEXT NOT NULL DEFAULT '',
      outcome TEXT NOT NULL DEFAULT 'ok', detail TEXT NOT NULL DEFAULT '');
    CREATE INDEX events_session ON events(session_id, id);
"""

# 2. a session's title; a message's sender as the caller who told it (kind and ref: a session by its id), `sender` staying the word shown.
# The messages already there: the Director; a sender that is the name of exactly one session, that session; any other, the engine.
SCHEMA_V2 = """
    ALTER TABLE sessions ADD COLUMN title TEXT NOT NULL DEFAULT '';
    ALTER TABLE messages ADD COLUMN sender_kind TEXT NOT NULL DEFAULT 'director' CHECK (sender_kind IN ('director', 'session', 'engine'));
    ALTER TABLE messages ADD COLUMN sender_ref TEXT NOT NULL DEFAULT '';
    UPDATE messages SET sender_kind = 'engine', sender_ref = sender WHERE sender <> 'director';
    UPDATE messages SET sender_kind = 'session', sender_ref = (SELECT n.id FROM sessions n WHERE n.name = messages.sender)
      WHERE sender <> 'director' AND (SELECT COUNT(*) FROM sessions n WHERE n.name = messages.sender) = 1;
"""

# 4. Session names no other brick (ADR 0016): an owner's kind is no longer a list that names them, but any lowercase word; the
# sessions table is rebuilt for it (SQLite cannot drop a CHECK; the ledger runs a migration with the foreign keys off). A message's
# `sender` column goes: its sender is `sender_kind` and `sender_ref`, and a name is read when it is shown.
SCHEMA_V3 = """
    CREATE TABLE sessions_v3 (
      id TEXT PRIMARY KEY, name TEXT NOT NULL, started_at TEXT NOT NULL,
      owner_kind TEXT NOT NULL CHECK (owner_kind GLOB '[a-z]*' AND owner_kind <> 'engine'),
      owner_ref TEXT NOT NULL DEFAULT '',
      requester_kind TEXT NOT NULL CHECK (requester_kind IN ('director', 'session', 'engine')),
      requester_ref TEXT NOT NULL DEFAULT '',
      status TEXT NOT NULL CHECK (status IN ('held', 'starting', 'running', 'done', 'failed', 'stopped', 'lost')),
      cwd TEXT NOT NULL DEFAULT '', model TEXT NOT NULL DEFAULT '',
      effort TEXT NOT NULL DEFAULT '' CHECK (effort IN ('', 'low', 'medium', 'high', 'xhigh', 'max')),
      role TEXT NOT NULL DEFAULT '', thread TEXT NOT NULL DEFAULT '',
      ended_at TEXT, cost_usd REAL NOT NULL DEFAULT 0, archived_at TEXT, archived_reason TEXT NOT NULL DEFAULT '',
      title TEXT NOT NULL DEFAULT '');
    INSERT INTO sessions_v3 (id, name, started_at, owner_kind, owner_ref, requester_kind, requester_ref, status, cwd, model, effort,
      role, thread, ended_at, cost_usd, archived_at, archived_reason, title)
      SELECT id, name, started_at, owner_kind, owner_ref, requester_kind, requester_ref, status, cwd, model, effort,
      role, thread, ended_at, cost_usd, archived_at, archived_reason, title FROM sessions;
    DROP TABLE sessions;
    ALTER TABLE sessions_v3 RENAME TO sessions;
    CREATE UNIQUE INDEX sessions_live_name ON sessions(name) WHERE archived_at IS NULL;
    CREATE INDEX sessions_name ON sessions(name);
    CREATE INDEX sessions_owner ON sessions(owner_kind, owner_ref);
    ALTER TABLE messages DROP COLUMN sender;
"""

# 9. what a run saw of the account's rate limit: the windows Claude Code last reported in its stream, and when they were read.
SCHEMA_V4 = """
    ALTER TABLE runs ADD COLUMN rate_limits TEXT NOT NULL DEFAULT '';
    ALTER TABLE runs ADD COLUMN rate_limits_at TEXT;
    CREATE INDEX runs_rate_limits_at ON runs(rate_limits_at) WHERE rate_limits_at IS NOT NULL;
"""

# 21. a session's launch arguments: what its starter adds to each run's command line, a JSON list kept and given, never read (ADR 0032).
SCHEMA_V5 = """
    ALTER TABLE sessions ADD COLUMN args TEXT NOT NULL DEFAULT '';
"""

# 22. a message's attached files: the names the media keeps them under, one per line.
SCHEMA_V6 = """
    ALTER TABLE messages ADD COLUMN files TEXT NOT NULL DEFAULT '';
"""

# 35. how full a session's context was at the end of its last run that said so: what it held, its model's window, the model served.
SCHEMA_V7 = """
    ALTER TABLE sessions ADD COLUMN context_used INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE sessions ADD COLUMN context_window INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE sessions ADD COLUMN context_model TEXT NOT NULL DEFAULT '';
"""

# 42. session_ceilings: the caps on this machine's runs, set from the console (one row; no row, or a NULL cap: the environment's).
SCHEMA_V8 = """
    CREATE TABLE session_ceilings (id INTEGER PRIMARY KEY CHECK (id = 1), cap INTEGER CHECK (cap BETWEEN 1 AND 99));
"""

# 43. session_ceilings.budget_usd, budget_period: the budget over a sliding period (both NULL, or no row: no budget).
SCHEMA_V9 = """
    ALTER TABLE session_ceilings ADD COLUMN budget_usd REAL CHECK (budget_usd > 0);
    ALTER TABLE session_ceilings ADD COLUMN budget_period TEXT CHECK (budget_period IN ('day', 'week', 'month'));
"""

# 46. a run's cost by model: what each model served of it, written when the run ends and its `result` says it (`modelUsage`).
SCHEMA_V10 = """
    CREATE TABLE run_models (
      run_id TEXT NOT NULL REFERENCES runs(id), model TEXT NOT NULL, cost_usd REAL NOT NULL,
      input_tokens INTEGER NOT NULL DEFAULT 0, output_tokens INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (run_id, model));
"""

# How a dataclass of the brick lies in its table: each field is the column of its name, but for these (renamed), and a party (an
# `Owner`, a `Caller`) is two columns, `<column>_kind` and `<column>_ref`. `_row` writes a row from it, `_load` reads it back.
_COLUMN = {"session": "session_id", "run": "run_id", "requested_by": "by", "by": "sender"}
_PARTY: dict[str, type[Owner] | type[Caller]] = {"owner": Owner, "requester": Caller, "requested_by": Caller, "by": Caller, "actor": Caller}
_PAIRS = "(SELECT json_extract(value, '$[0]'), json_extract(value, '$[1]') FROM json_each(?))"  # the owners: a JSON list of [kind, ref]
_LIVE = "('starting', 'running')"
_FROM = (
    " FROM sessions s"
    " LEFT JOIN sessions o ON s.owner_kind = 'session' AND o.id = s.owner_ref"
    " LEFT JOIN sessions q ON s.requester_kind = 'session' AND q.id = s.requester_ref"
)
_LISTED = (
    "SELECT s.*,"
    " (SELECT COUNT(*) FROM runs r WHERE r.session_id = s.id) AS n_runs,"
    " (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id AND m.state = 'pending') AS n_pending,"
    " (SELECT COUNT(*) FROM sessions c WHERE c.owner_kind = 'session' AND c.owner_ref = s.id AND c.archived_at IS NULL) AS n_sub_sessions,"
    " COALESCE(o.name, '') AS owner_name, COALESCE(q.name, '') AS requester_name" + _FROM
)
# The orders a list can take: a column, read so that descending is the natural way (the newest, the dearest, what needs an eye first).
# The status ranks what runs, then what waits, then what went wrong, then what was stopped, then what is done.
SORTS = {
    "started": "s.started_at",
    "cost": "s.cost_usd",
    "name": "s.name",
    "status": "CASE s.status WHEN 'running' THEN 6 WHEN 'starting' THEN 5 WHEN 'held' THEN 4 WHEN 'failed' THEN 3 WHEN 'lost' THEN 2"
    " WHEN 'stopped' THEN 1 ELSE 0 END",
}
# What a search looks into: the session's name, id, folder, role, thread, and its owner (the kind, and the name of the session that owns it).
_SEARCHED = ("s.name", "s.id", "s.cwd", "s.role", "s.thread", "s.owner_kind", "o.name")


def _where(
    id: str,
    status: str,
    statuses: tuple[str, ...],
    owner: Owner | None,
    role: str,
    thread: str,
    archived: bool | None,
    query: str,
    roots: bool = False,
    owners: tuple[Owner, ...] = (),
) -> tuple[str, list[Any]]:
    terms: list[str] = []
    args: list[Any] = []
    for column, value in (("s.id", id), ("s.status", status), ("s.role", role), ("s.thread", thread)):
        if value:
            terms.append(f"{column}=?")
            args.append(value)
    if statuses:
        terms.append(f"s.status IN ({','.join('?' * len(statuses))})")
        args += statuses
    if owner is not None:
        terms.append("s.owner_kind=? AND s.owner_ref=?")
        args += [owner.kind, owner.ref]
    if owners:
        terms.append(f"(s.owner_kind, s.owner_ref) IN {_PAIRS}")  # one parameter: a chain of ORs stops at 1000
        args.append(json.dumps([[o.kind, o.ref] for o in owners]))
    if roots:
        terms.append("s.owner_kind != 'session'")
    if archived is not None:
        terms.append("s.archived_at IS NOT NULL" if archived else "s.archived_at IS NULL")
    if text := query.strip().lower():
        like = "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        terms.append("(" + " OR ".join(f"LOWER(COALESCE({c}, '')) LIKE ? ESCAPE '\\'" for c in _SEARCHED) + ")")
        args += [like] * len(_SEARCHED)
    return (" WHERE " + " AND ".join(terms) if terms else ""), args


def _row(obj: DataclassInstance) -> dict[str, Any]:
    row: dict[str, Any] = {}
    for f in fields(obj):
        value, column = getattr(obj, f.name), _COLUMN.get(f.name, f.name)
        if f.name in _PARTY:
            row[f"{column}_kind"], row[f"{column}_ref"] = value.kind, value.ref
        elif not (f.name == "id" and value is None):  # a row the ledger numbers
            row[column] = value
    return row


def _load[T: DataclassInstance](cls: type[T], r: sqlite3.Row) -> T:
    kw: dict[str, Any] = {}
    for f in fields(cls):
        column = _COLUMN.get(f.name, f.name)
        kw[f.name] = _PARTY[f.name](r[f"{column}_kind"], r[f"{column}_ref"]) if f.name in _PARTY else r[column]
    return cls(**kw)


def _insert(table: str, row: dict[str, Any], upsert: bool = False) -> tuple[str, list[Any]]:
    """The statement that writes `row` into `table` (or, with `upsert`, updates the row of its id), and its arguments."""
    sql = f"INSERT INTO {table} ({','.join(row)}) VALUES ({','.join('?' * len(row))})"
    if upsert:
        sql += " ON CONFLICT(id) DO UPDATE SET " + ",".join(f"{c}=excluded.{c}" for c in row if c != "id")
    return sql, list(row.values())


class SessionStore:
    def __init__(self, ledger: Ledger):
        self._ledger = ledger
        self._db = ledger.db

    def transaction(self) -> AbstractContextManager[None]:
        """One write transaction on the ledger (BEGIN IMMEDIATE): what is read inside is not changed by another process before the
        commit, and everything written is kept whole, or not at all."""
        return self._ledger.transaction()

    # ------------------------------------------------------------------------------------------------------------- sessions

    def session(self, key: str) -> SessionEntry | None:
        """One session by uuid, else by name (the one not archived, else the newest that carried it), else by a unique uuid prefix of
        `MIN_PREFIX` characters or more. None when nothing matches or the prefix is ambiguous."""
        row = self._db.execute("SELECT * FROM sessions WHERE id=?", (key,)).fetchone()
        if row is None and key:
            row = self._db.execute(
                "SELECT * FROM sessions WHERE name=? ORDER BY archived_at IS NOT NULL, started_at DESC, id DESC LIMIT 1", (key,)
            ).fetchone()
        if row is None and len(key) >= MIN_PREFIX:
            like = key.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            rows = self._db.execute("SELECT * FROM sessions WHERE id LIKE ? ESCAPE '\\' LIMIT 2", (like,)).fetchall()
            row = rows[0] if len(rows) == 1 else None
        return _load(SessionEntry, row) if row else None

    def held(self, owner: Owner, role: str) -> SessionEntry | None:
        """The session `owner` holds in `role`: the one not archived first (the newest started), else the newest archived. Among
        those started in the same second, the last saved, as `listed` orders them: a brick above that picks among what it listed
        (`agent.model.held`) picks the same one."""
        row = self._db.execute(
            "SELECT * FROM sessions WHERE owner_kind=? AND owner_ref=? AND role=?"
            " ORDER BY archived_at IS NOT NULL, started_at DESC, rowid DESC LIMIT 1",
            (owner.kind, owner.ref, role),
        ).fetchone()
        return _load(SessionEntry, row) if row else None

    def named(self, name: str) -> SessionEntry | None:
        """The session not archived that carries exactly this name: never a uuid, never a prefix."""
        row = self._db.execute("SELECT * FROM sessions WHERE name=? AND archived_at IS NULL", (name,)).fetchone()
        return _load(SessionEntry, row) if row else None

    def names(self, ids: Iterable[str]) -> dict[str, str]:
        """The name of each of these session ids that exists (the others are left out)."""
        rows = self._db.execute(
            "SELECT id, name FROM sessions WHERE id IN (SELECT value FROM json_each(?))", (json.dumps(sorted(set(ids))),)
        )
        return {r["id"]: r["name"] for r in rows}

    def family(self, root: str, limit: int) -> tuple[list[SessionEntry], list[Run], list[Message]]:
        """The sessions below `root`, itself included (those whose owner is a session, recursively), at most `limit` of them, the nearest
        first; their runs, and every message told to one of them in the ledger's order. One recursive query, three reads, no write."""
        found = [
            _load(SessionEntry, r)
            for r in self._db.execute(
                "WITH RECURSIVE t(id, depth) AS (SELECT id, 0 FROM sessions WHERE id=?"
                " UNION SELECT s.id, t.depth+1 FROM sessions s JOIN t ON s.owner_kind='session' AND s.owner_ref=t.id WHERE t.depth < 64)"
                " SELECT s.* FROM t JOIN sessions s ON s.id=t.id ORDER BY t.depth, s.started_at, s.id LIMIT ?",
                (root, limit),
            )
        ]
        ids = json.dumps([s.id for s in found])
        in_tree = "session_id IN (SELECT value FROM json_each(?))"
        runs = [_load(Run, r) for r in self._db.execute(f"SELECT * FROM runs WHERE {in_tree} ORDER BY session_id, n", (ids,))]
        said = [_load(Message, r) for r in self._db.execute(f"SELECT * FROM messages WHERE {in_tree} ORDER BY id", (ids,))]
        return found, runs, said

    def name_taken(self, name: str) -> bool:
        """A session not archived carries this name."""
        return self._db.execute("SELECT 1 FROM sessions WHERE name=? AND archived_at IS NULL", (name,)).fetchone() is not None

    def save_session(self, s: SessionEntry) -> None:
        self._db.execute(*_insert("sessions", _row(s), upsert=True))

    def listed(
        self,
        *,
        id: str = "",
        status: str = "",
        statuses: tuple[str, ...] = (),
        owner: Owner | None = None,
        owners: tuple[Owner, ...] = (),
        role: str = "",
        thread: str = "",
        archived: bool | None = None,
        query: str = "",
        roots: bool = False,
        sort: str = "started",
        asc: bool = False,
        limit: int = 0,
        offset: int = 0,
    ) -> list[Listed]:
        """Sessions as a read shows them, newest first, in one query. Each argument given narrows the list: `status` is one status,
        `statuses` any of several; `owners` any of several; `archived` True or False keeps only the archived or the other ones; `query`
        is a text searched in the name, id, folder, role, thread and owner (case ignored); `roots` keeps the roots of their trees (no
        session owns them). `sort` is a key of `SORTS`, descending unless `asc`, the newest first among equals. `limit` caps the count
        (0: all) after `offset` skipped some. Each says what its tree does and costs (`trees`)."""
        where, args = _where(id, status, statuses, owner, role, thread, archived, query, roots, owners)
        sql = _LISTED + where + f" ORDER BY {SORTS[sort]} {'ASC' if asc else 'DESC'}, s.started_at DESC, s.rowid DESC"
        if limit:
            sql += " LIMIT ?"
            args.append(limit)
        elif offset:
            sql += " LIMIT -1"  # SQLite wants a LIMIT before an OFFSET
        if offset:
            sql += " OFFSET ?"
            args.append(offset)
        rows = self._db.execute(sql, args).fetchall()
        trees = self.trees([r["id"] for r in rows])
        return [
            Listed(
                _load(SessionEntry, r),
                runs=r["n_runs"],
                pending=r["n_pending"],
                sub_sessions=r["n_sub_sessions"],
                owner_name=r["owner_name"],
                requester_name=r["requester_name"],
                tree_active=trees[r["id"]][0],
                tree_pending=trees[r["id"]][1],
                tree_cost=trees[r["id"]][2],
            )
            for r in rows
        ]

    def trees(self, ids: list[str]) -> dict[str, tuple[int, int, float]]:
        """What the tree of each of these sessions does and costs: how many sessions below it (archived ones too) are in a run, how
        many have a message waiting for a place, and what the whole tree cost, itself included. One recursive query."""
        if not ids:
            return {}
        rows = self._db.execute(
            "WITH RECURSIVE t(root, id, depth) AS (SELECT value, value, 0 FROM json_each(?)"
            " UNION SELECT t.root, s.id, t.depth+1 FROM sessions s JOIN t ON s.owner_kind='session' AND s.owner_ref=t.id WHERE t.depth < 64)"
            f" SELECT t.root, SUM(t.depth > 0 AND s.status IN {_LIVE}) AS active,"
            " SUM(t.depth > 0 AND EXISTS (SELECT 1 FROM messages m WHERE m.session_id = s.id AND m.state = 'pending')) AS pending,"
            " SUM(s.cost_usd) AS cost"
            " FROM t JOIN sessions s ON s.id=t.id GROUP BY t.root",
            (json.dumps(ids),),
        )
        return {r["root"]: (int(r["active"]), int(r["pending"]), round(float(r["cost"]), 6)) for r in rows}

    def counted(
        self,
        *,
        status: str = "",
        statuses: tuple[str, ...] = (),
        owner: Owner | None = None,
        owners: tuple[Owner, ...] = (),
        role: str = "",
        thread: str = "",
        archived: bool | None = None,
        query: str = "",
        roots: bool = False,
    ) -> int:
        """How many sessions `listed` would find with the same arguments, whatever its limit and offset."""
        where, args = _where("", status, statuses, owner, role, thread, archived, query, roots, owners)
        return int(self._db.execute("SELECT COUNT(*)" + _FROM + where, args).fetchone()[0])

    def by_status(self) -> dict[str, int]:
        """How many sessions not archived are in each status (a status nobody is in is left out)."""
        rows = self._db.execute("SELECT status, COUNT(*) FROM sessions WHERE archived_at IS NULL GROUP BY status ORDER BY status")
        return {r[0]: int(r[1]) for r in rows}

    def spent(self, since: str) -> float:
        """What the runs started at or after `since` cost, in dollars (a run that has not said yet counts for nothing)."""
        return float(self._db.execute("SELECT COALESCE(SUM(cost_usd), 0) FROM runs WHERE started_at >= ?", (since,)).fetchone()[0])

    def ceiling_cap(self) -> int | None:
        """The cap on the runs of the machine that was set, or None: the environment's."""
        row = self._db.execute("SELECT cap FROM session_ceilings WHERE id = 1").fetchone()
        return None if row is None else row[0]

    def set_ceiling_cap(self, cap: int | None) -> None:
        self._db.execute("INSERT INTO session_ceilings (id, cap) VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET cap = excluded.cap", (cap,))

    def ceiling_budget(self) -> tuple[float, Period] | None:
        """The budget that was set, in dollars over its sliding period, or None: no budget."""
        row = self._db.execute("SELECT budget_usd, budget_period FROM session_ceilings WHERE id = 1").fetchone()
        return None if row is None or row[0] is None else (row[0], cast(Period, row[1]))  # one of the periods: the CHECK of the column

    def set_ceiling_budget(self, budget: tuple[float, str] | None) -> None:
        usd, period = budget or (None, None)
        self._db.execute(
            "INSERT INTO session_ceilings (id, budget_usd, budget_period) VALUES (1, ?, ?)"
            " ON CONFLICT(id) DO UPDATE SET budget_usd = excluded.budget_usd, budget_period = excluded.budget_period",
            (usd, period),
        )

    # ----------------------------------------------------------------------------------------------------------------- runs

    def runs(self, session: str) -> list[Run]:
        """The runs of a session, oldest first."""
        return [_load(Run, r) for r in self._db.execute("SELECT * FROM runs WHERE session_id=? ORDER BY n", (session,))]

    def run(self, id: str) -> Run | None:
        row = self._db.execute("SELECT * FROM runs WHERE id=?", (id,)).fetchone()
        return _load(Run, row) if row else None

    def live_runs(self) -> list[Run]:
        """Every live run of the ledger, oldest first."""
        return [_load(Run, r) for r in self._db.execute(f"SELECT * FROM runs WHERE status IN {_LIVE} ORDER BY started_at, id")]

    def count_live_runs(self) -> int:
        return int(self._db.execute(f"SELECT COUNT(*) FROM runs WHERE status IN {_LIVE}").fetchone()[0])

    def last_rate_limits(self) -> Run | None:
        """The run that read the account's rate limits last, or None when no run has."""
        row = self._db.execute(
            "SELECT * FROM runs WHERE rate_limits_at IS NOT NULL ORDER BY rate_limits_at DESC, id DESC LIMIT 1"
        ).fetchone()
        return _load(Run, row) if row else None

    def save_run(self, r: Run) -> None:
        self._db.execute(*_insert("runs", _row(r), upsert=True))

    def save_run_models(self, run: str, served: Iterable[ModelUsage]) -> None:
        """What each model served of this run, written once it has ended (a second write replaces the first)."""
        self._db.execute("DELETE FROM run_models WHERE run_id=?", (run,))
        for u in served:
            self._db.execute("INSERT INTO run_models VALUES (?, ?, ?, ?, ?)", (run, u.model, u.cost_usd, u.input_tokens, u.output_tokens))

    def served(self, runs: Iterable[str]) -> dict[str, list[ModelUsage]]:
        """What each of these runs says its models served (a run that did not say is left out)."""
        rows = self._db.execute(
            "SELECT run_id, model, cost_usd, input_tokens, output_tokens FROM run_models"
            " WHERE run_id IN (SELECT value FROM json_each(?)) ORDER BY run_id, model",
            (json.dumps(sorted(set(runs))),),
        )
        found: dict[str, list[ModelUsage]] = {}
        for r in rows:
            found.setdefault(r["run_id"], []).append(ModelUsage(r["model"], r["cost_usd"], r["input_tokens"], r["output_tokens"]))
        return found

    def runs_below(self, owners: tuple[Owner, ...]) -> list[tuple[Run, str]]:
        """The runs of the sessions these owners hold and of every session below them, each with the model its session asked for."""
        rows = self._db.execute(
            "WITH RECURSIVE t(id, depth) AS (SELECT s.id, 0 FROM sessions s"
            f" WHERE (s.owner_kind, s.owner_ref) IN {_PAIRS}"
            " UNION SELECT s.id, t.depth+1 FROM sessions s JOIN t ON s.owner_kind='session' AND s.owner_ref=t.id WHERE t.depth < 64)"
            " SELECT r.*, s.model AS asked FROM (SELECT DISTINCT id FROM t) u JOIN sessions s ON s.id=u.id JOIN runs r ON r.session_id=s.id"
            " ORDER BY r.started_at, r.id",
            (json.dumps([[o.kind, o.ref] for o in owners]),),
        )
        return [(_load(Run, r), r["asked"]) for r in rows]

    # ------------------------------------------------------------------------------------------------------------- messages

    def add_message(self, m: Message) -> Message:
        """A message, `pending`, last in line for its session. Returns it with its `id`."""
        cur = self._db.execute(*_insert("messages", _row(m)))
        return replace(m, id=cur.lastrowid)

    def messages(self, session: str) -> list[Message]:
        return [_load(Message, r) for r in self._db.execute("SELECT * FROM messages WHERE session_id=? ORDER BY id", (session,))]

    def pending(self, session: str) -> list[Message]:
        """What waits for a session, in the order it was told."""
        sql = "SELECT * FROM messages WHERE session_id=? AND state='pending' ORDER BY id"
        return [_load(Message, r) for r in self._db.execute(sql, (session,))]

    def deliver(self, ids: Iterable[int], run: str, at: str) -> int:
        """These messages read by `run` at `at`: one batch. Only pending ones move. Returns the count."""
        ids = list(ids)
        marks = ",".join("?" * len(ids))
        sql = f"UPDATE messages SET state='delivered', run_id=?, delivered_at=? WHERE state='pending' AND id IN ({marks})"
        return self._db.execute(sql, [run, at, *ids]).rowcount if ids else 0

    def undeliver(self, run: str) -> int:
        """The messages a run was to read, pending again (its launch failed)."""
        return self._db.execute("UPDATE messages SET state='pending', run_id='', delivered_at=NULL WHERE run_id=?", (run,)).rowcount

    def count_pending(self) -> int:
        return int(self._db.execute("SELECT COUNT(*) FROM messages WHERE state='pending'").fetchone()[0])

    def waiting(self) -> list[SessionEntry]:
        """The sessions to wake, archived or not: a pending message and no live run (a held start has no run at all), oldest first."""
        sql = (
            "SELECT s.* FROM sessions s"
            f" WHERE NOT EXISTS (SELECT 1 FROM runs r WHERE r.session_id=s.id AND r.status IN {_LIVE})"
            " AND EXISTS (SELECT 1 FROM messages m WHERE m.session_id=s.id AND m.state='pending') ORDER BY s.started_at, s.id"
        )
        return [_load(SessionEntry, r) for r in self._db.execute(sql)]

    # ---------------------------------------------------------------------------------------------------------------- trail

    def log(self, e: Event) -> None:
        self._db.execute(*_insert("events", _row(e)))

    def settled(self, after: int) -> list[tuple[int, Run, SessionEntry]]:
        """The runs settled after the line `after` of the trail (its id), in the order they were, each with that line's id and its session."""
        rows = self._db.execute(
            "SELECT e.id AS line, r.* FROM events e JOIN runs r ON r.id = e.run_id WHERE e.verb = 'settle' AND e.id > ? ORDER BY e.id",
            (after,),
        ).fetchall()
        found = []
        for row in rows:
            run = _load(Run, row)
            s = self.session(run.session)
            assert s is not None  # a run's session is never deleted
            found.append((int(row["line"]), run, s))
        return found

    def last_line(self) -> int:
        """The id of the trail's last line, 0 when it has none."""
        return int(self._db.execute("SELECT COALESCE(MAX(id), 0) FROM events").fetchone()[0])

    def events(self, session: str, limit: int = 0) -> list[Event]:
        """A session's trail, newest first; the latest `limit` lines (0: all)."""
        sql = "SELECT * FROM events WHERE session_id=? ORDER BY id DESC" + (" LIMIT ?" if limit else "")
        return [_load(Event, r) for r in self._db.execute(sql, (session, limit) if limit else (session,)).fetchall()]
