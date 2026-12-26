"""store: the Session brick's tables in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`), rows in and out as the
brick's dataclasses. It writes only its own tables: `sessions`, `runs`, `messages` (what was told, read or not) and `events` (the
append-only trail). The file's machinery (WAL, migrations, transactions, `:memory:` for a test) is the kernel's `Ledger`.

    store.session("lead")                     # by uuid, by name (the one not archived, else the newest), by a unique prefix (4+)
    store.listed(owner=Owner("ticket", "12")) # what a read shows: entries with their counts and the names behind owner and requester"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import fields, replace
from functools import cache
from typing import TYPE_CHECKING, Any, cast

from debussy.kernel.caller import Caller, Owner
from debussy.kernel.caller import key as party_key
from debussy.kernel.sqlite import PAIRS, Ledger, pairs
from debussy.kernel.text import clipped_title
from debussy.session.model import (
    SAID_MAX,
    Event,
    Listed,
    Message,
    ModelUsage,
    Period,
    Run,
    SessionEntry,
    SessionState,
    cut_by_quota,
    leaving,
)

if TYPE_CHECKING:
    from _typeshed import DataclassInstance

MIN_PREFIX = 4

# One entry of `schema.MIGRATIONS` each: a change of these tables is a new constant here and a new entry at the end of that tuple, never an edit of an old one.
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

# The messages already there: the Director; a sender that is the name of exactly one session, that session; any other, the engine.
SCHEMA_V2 = """
    ALTER TABLE sessions ADD COLUMN title TEXT NOT NULL DEFAULT '';
    ALTER TABLE messages ADD COLUMN sender_kind TEXT NOT NULL DEFAULT 'director' CHECK (sender_kind IN ('director', 'session', 'engine'));
    ALTER TABLE messages ADD COLUMN sender_ref TEXT NOT NULL DEFAULT '';
    UPDATE messages SET sender_kind = 'engine', sender_ref = sender WHERE sender <> 'director';
    UPDATE messages SET sender_kind = 'session', sender_ref = (SELECT n.id FROM sessions n WHERE n.name = messages.sender)
      WHERE sender <> 'director' AND (SELECT COUNT(*) FROM sessions n WHERE n.name = messages.sender) = 1;
"""

# Session names no other brick (ADR 0016): an owner's kind is any lowercase word; the sessions table is rebuilt for it (SQLite cannot drop a CHECK; the ledger runs a migration with the foreign keys off).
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

SCHEMA_V4 = """
    ALTER TABLE runs ADD COLUMN rate_limits TEXT NOT NULL DEFAULT '';
    ALTER TABLE runs ADD COLUMN rate_limits_at TEXT;
    CREATE INDEX runs_rate_limits_at ON runs(rate_limits_at) WHERE rate_limits_at IS NOT NULL;
"""

SCHEMA_V5 = """
    ALTER TABLE sessions ADD COLUMN args TEXT NOT NULL DEFAULT '';
"""

SCHEMA_V6 = """
    ALTER TABLE messages ADD COLUMN files TEXT NOT NULL DEFAULT '';
"""

SCHEMA_V7 = """
    ALTER TABLE sessions ADD COLUMN context_used INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE sessions ADD COLUMN context_window INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE sessions ADD COLUMN context_model TEXT NOT NULL DEFAULT '';
"""

# One row; no row, or a NULL cap: the environment's.
SCHEMA_V8 = """
    CREATE TABLE session_ceilings (id INTEGER PRIMARY KEY CHECK (id = 1), cap INTEGER CHECK (cap BETWEEN 1 AND 99));
"""

# Both NULL, or no row: no budget.
SCHEMA_V9 = """
    ALTER TABLE session_ceilings ADD COLUMN budget_usd REAL CHECK (budget_usd > 0);
    ALTER TABLE session_ceilings ADD COLUMN budget_period TEXT CHECK (budget_period IN ('day', 'week', 'month'));
"""

SCHEMA_V10 = """
    CREATE TABLE run_models (
      run_id TEXT NOT NULL REFERENCES runs(id), model TEXT NOT NULL, cost_usd REAL NOT NULL,
      input_tokens INTEGER NOT NULL DEFAULT 0, output_tokens INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (run_id, model));
"""

# A run's cost is its own: Claude Code reports a total over the whole session, so a run costs that total minus the one its session's last run ended on (`sessions.cost_base_usd`, per model `session_model_base`). This rewrites every run's cost from the cumulative totals kept so far, irreversibly: a series that goes down is a new cumulative, a run with no cost stays as it is. A run still going keeps its base out: it moves at its end.
# `session_ceilings.recomputed` says that the ledger's costs were recomputed (set only when there was something to recompute); the first read stamps it (`recomputed_at`), for the line of the Director's attention.
SCHEMA_V11 = """
    ALTER TABLE sessions ADD COLUMN cost_base_usd REAL NOT NULL DEFAULT 0;
    CREATE TABLE session_model_base (
      session_id TEXT NOT NULL REFERENCES sessions(id), model TEXT NOT NULL, cost_usd REAL NOT NULL,
      input_tokens INTEGER NOT NULL DEFAULT 0, output_tokens INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (session_id, model));
    ALTER TABLE session_ceilings ADD COLUMN recomputed INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE session_ceilings ADD COLUMN recomputed_at TEXT;

    CREATE TEMP TABLE cum_run AS
      SELECT id, session_id, n, status, cost_usd AS cum,
        LAG(cost_usd) OVER (PARTITION BY session_id ORDER BY n) AS prev
      FROM runs WHERE cost_usd > 0;
    CREATE TEMP TABLE cum_model AS
      SELECT r.id AS run_id, r.session_id, r.n, r.status, m.model, m.cost_usd AS cum, m.input_tokens AS cum_in, m.output_tokens AS cum_out,
        LAG(m.cost_usd) OVER w AS prev, LAG(m.input_tokens) OVER w AS prev_in, LAG(m.output_tokens) OVER w AS prev_out
      FROM run_models m JOIN runs r ON r.id = m.run_id
      WINDOW w AS (PARTITION BY r.session_id, m.model ORDER BY r.n);

    INSERT INTO session_model_base
      SELECT session_id, model, cum, cum_in, cum_out FROM (
        SELECT *, ROW_NUMBER() OVER (PARTITION BY session_id, model ORDER BY n DESC) AS k
        FROM cum_model WHERE status NOT IN ('starting', 'running')) WHERE k = 1;
    UPDATE sessions SET cost_base_usd = COALESCE((
      SELECT cum FROM cum_run WHERE session_id = sessions.id AND status NOT IN ('starting', 'running') ORDER BY n DESC LIMIT 1), 0);

    -- the first run of a session that has models, when an earlier run of it cost something and has none: its models say the whole past
    CREATE TEMP TABLE scaled AS
      SELECT f.run_id, CASE WHEN w.whole > 0 THEN
        (CASE WHEN c.prev IS NOT NULL AND c.cum >= c.prev THEN c.cum - c.prev ELSE c.cum END) / w.whole ELSE 0 END AS k
      FROM (SELECT run_id, session_id, MIN(n) AS n FROM cum_model GROUP BY session_id) f
      JOIN cum_run c ON c.id = f.run_id
      JOIN (SELECT run_id, SUM(cum) AS whole FROM cum_model GROUP BY run_id) w ON w.run_id = f.run_id
      WHERE EXISTS (SELECT 1 FROM cum_run e WHERE e.session_id = f.session_id AND e.n < f.n);
    UPDATE run_models SET
      cost_usd = ROUND((SELECT CASE WHEN x.prev IS NOT NULL AND x.cum >= x.prev THEN x.cum - x.prev ELSE x.cum END
                        FROM cum_model x WHERE x.run_id = run_models.run_id AND x.model = run_models.model)
                       * COALESCE((SELECT k FROM scaled WHERE run_id = run_models.run_id), 1), 7),
      input_tokens = CAST(ROUND((SELECT CASE WHEN x.prev_in IS NOT NULL AND x.cum_in >= x.prev_in THEN x.cum_in - x.prev_in ELSE x.cum_in END
                                 FROM cum_model x WHERE x.run_id = run_models.run_id AND x.model = run_models.model)
                                * COALESCE((SELECT k FROM scaled WHERE run_id = run_models.run_id), 1)) AS INTEGER),
      output_tokens = CAST(ROUND((SELECT CASE WHEN x.prev_out IS NOT NULL AND x.cum_out >= x.prev_out THEN x.cum_out - x.prev_out ELSE x.cum_out END
                                  FROM cum_model x WHERE x.run_id = run_models.run_id AND x.model = run_models.model)
                                 * COALESCE((SELECT k FROM scaled WHERE run_id = run_models.run_id), 1)) AS INTEGER);

    UPDATE runs SET cost_usd = ROUND((SELECT CASE WHEN c.prev IS NOT NULL AND c.cum >= c.prev THEN c.cum - c.prev ELSE c.cum END
                                      FROM cum_run c WHERE c.id = runs.id), 7)
      WHERE id IN (SELECT id FROM cum_run);
    UPDATE sessions SET cost_usd = ROUND(COALESCE((SELECT SUM(cost_usd) FROM runs WHERE session_id = sessions.id), 0), 6);

    INSERT INTO session_ceilings (id, recomputed) SELECT 1, 1 WHERE EXISTS (SELECT 1 FROM cum_run)
      ON CONFLICT(id) DO UPDATE SET recomputed = 1;
    DROP TABLE scaled;
    DROP TABLE cum_model;
    DROP TABLE cum_run;
"""

SCHEMA_V12 = """
    ALTER TABLE messages ADD COLUMN lead INTEGER NOT NULL DEFAULT 0;
"""

# 68. what a run's owner expected of it, and the tools it lacked: the run is launched in one process and judged in another (the pass).
SCHEMA_V13 = """
    ALTER TABLE runs ADD COLUMN expects TEXT NOT NULL DEFAULT '';
    ALTER TABLE runs ADD COLUMN missing TEXT NOT NULL DEFAULT '';
"""

SCHEMA_V14 = """
    ALTER TABLE runs ADD COLUMN debussy TEXT NOT NULL DEFAULT '';
"""

# Reads that scanned tables which only grow (live runs, a period's spend, a session's messages) go by an index. `runs_live` holds the few live runs alone; its WHERE is `_LIVE`'s, word for word.
SCHEMA_V15 = """
    CREATE INDEX runs_live ON runs(status) WHERE status IN ('starting', 'running');
    CREATE INDEX runs_started ON runs(started_at, cost_usd);
    CREATE INDEX messages_session ON messages(session_id, id);
"""

SCHEMA_V16 = """
    CREATE INDEX messages_sender ON messages(sender_kind, sender_ref, id);
"""

# A session's `Kit` (ADR 0090), as JSON, takes the place of `args`, which stay read for the sessions of before and are no longer written.
SCHEMA_V17 = """
    ALTER TABLE sessions ADD COLUMN kit TEXT NOT NULL DEFAULT '';
"""

# The harness a session runs on, fixed at its birth, and the id that harness gave it when it does not let the session choose (`native`, Vibe's), the one a resume goes by (ADR 0090). The sessions of before are Claude Code's.
SCHEMA_V18 = """
    ALTER TABLE sessions ADD COLUMN harness TEXT NOT NULL DEFAULT 'claude';
    ALTER TABLE sessions ADD COLUMN native TEXT NOT NULL DEFAULT '';
"""

# `run_skills`: a row says the run's stream was read and is never read again (`{}` when it called none or left no stream).
SCHEMA_V19 = """
    CREATE TABLE run_skills (
        run_id TEXT PRIMARY KEY REFERENCES runs(id),
        skills TEXT NOT NULL
    );
"""

# What a run said of each MCP server (ADR 0098): `runs.servers`, the servers its Kit gave it ('' when the Kit said nothing: the account's), and a row per server seen, `given` 1 or 0 by that list, NULL when there was none. No catch-up.
SCHEMA_V20 = """
    ALTER TABLE runs ADD COLUMN servers TEXT NOT NULL DEFAULT '';
    CREATE TABLE run_servers (
        run_id TEXT NOT NULL REFERENCES runs(id),
        server TEXT NOT NULL,
        status TEXT NOT NULL,
        ok INTEGER NOT NULL,
        ko INTEGER NOT NULL,
        given INTEGER,
        PRIMARY KEY (run_id, server)
    );
    CREATE INDEX run_servers_server ON run_servers(server);
"""

# `runs.instructions`: the fingerprint of the text a run was given (NULL not kept: before this migration, or launched by `args`; '' nothing given), `runs.resumed` (1 a `send`, 0 a `launch`, NULL before), and `instructions`, the text once by fingerprint.
SCHEMA_V21 = """
    ALTER TABLE runs ADD COLUMN instructions TEXT;
    ALTER TABLE runs ADD COLUMN resumed INTEGER;
    CREATE TABLE instructions (digest TEXT PRIMARY KEY, persona TEXT NOT NULL, text TEXT NOT NULL);
"""

# The last admission of the barriers over a message that waits, written when it changes and effaced at the launch, so that a read does not weigh the barriers again.
SCHEMA_V22 = """
    ALTER TABLE sessions ADD COLUMN hold_code TEXT NOT NULL DEFAULT '';
    ALTER TABLE sessions ADD COLUMN hold_why TEXT NOT NULL DEFAULT '';
    ALTER TABLE sessions ADD COLUMN hold_at TEXT NOT NULL DEFAULT '';
"""

# `runs.token_hash` is unique, so a hash finds one run; NULL for a run of before it, and the index lets any number of them be.
SCHEMA_V23 = """
    ALTER TABLE runs ADD COLUMN token_hash TEXT;
    CREATE UNIQUE INDEX runs_token_hash ON runs(token_hash);
"""

SCHEMA_V24 = """
    ALTER TABLE sessions ADD COLUMN runner TEXT NOT NULL DEFAULT '';
    CREATE INDEX sessions_runner ON sessions(runner);
"""

# `session_ceilings` per runner (ADR 0106, D5): the table is rebuilt with `runner` as its key, the one row it had becoming the Hub's (`''`), recomputed marks included. `set_by` and `set_at` sign a setting on its own row, for Session writes no Journal.
SCHEMA_V25 = """
    CREATE TABLE session_ceilings_v2 (
        runner TEXT PRIMARY KEY,
        cap INTEGER CHECK (cap BETWEEN 1 AND 99),
        budget_usd REAL CHECK (budget_usd > 0),
        budget_period TEXT CHECK (budget_period IN ('day', 'week', 'month')),
        recomputed INTEGER NOT NULL DEFAULT 0,
        recomputed_at TEXT,
        set_by TEXT NOT NULL DEFAULT '',
        set_at TEXT NOT NULL DEFAULT ''
    );
    INSERT INTO session_ceilings_v2 (runner, cap, budget_usd, budget_period, recomputed, recomputed_at)
        SELECT '', cap, budget_usd, budget_period, recomputed, recomputed_at FROM session_ceilings;
    DROP TABLE session_ceilings;
    ALTER TABLE session_ceilings_v2 RENAME TO session_ceilings;
"""

# `runs.tools` is 1 when the run kept the per-tool detail (NULL: it ended before, and is counted at the server's level alone). No catch-up (ADR 0098, D11).
SCHEMA_V26 = """
    CREATE TABLE run_tools (
        run_id TEXT NOT NULL REFERENCES runs(id),
        server TEXT NOT NULL,
        tool TEXT NOT NULL,
        ok INTEGER NOT NULL,
        ko INTEGER NOT NULL,
        PRIMARY KEY (run_id, server, tool)
    );
    CREATE INDEX run_tools_server ON run_tools(server);
    ALTER TABLE runs ADD COLUMN tools INTEGER;
"""

# `runs.sleep_cut`: 1 when the run's end was the machine's sleep, 0 for any other and for the runs of before it (no catch-up: they stay failures). The quota's cut reads on the run alone; the sleep's does not, so it is kept.
SCHEMA_V27 = """
    ALTER TABLE runs ADD COLUMN sleep_cut INTEGER NOT NULL DEFAULT 0;
"""

# `messages.ended`: the run of its sender whose end a message tells, by its number, so that a report is read by its fields and never by its
# sentence; 0 for any other message, and for the reports told before it.
SCHEMA_V28 = """
    ALTER TABLE messages ADD COLUMN ended INTEGER NOT NULL DEFAULT 0;
"""

# `sessions.last_ask`: the message that asks a session that leaves for its last run (ADR 0042, D5 ter), 0 when it is not leaving.
SCHEMA_V29 = """
    ALTER TABLE sessions ADD COLUMN last_ask INTEGER NOT NULL DEFAULT 0;
"""

# What a list asks of every session, read from an index: a row is some 4 KB, most of it what the session was launched with. The sessions not
# archived in the order they started, with what narrows and counts them (`archived_at`, though NULL there, lets the index answer alone);
# those of a role; and, by owner, which are archived and what each cost.
SCHEMA_V30 = """
    CREATE INDEX sessions_open ON sessions(started_at, status, owner_kind, archived_at) WHERE archived_at IS NULL;
    CREATE INDEX sessions_role ON sessions(role);
    DROP INDEX sessions_owner;
    CREATE INDEX sessions_owner ON sessions(owner_kind, owner_ref, archived_at, cost_usd);
"""

# `run_skills.served`: a stopped run is never settled, so what it said of the MCP servers is kept by the pass, once; 1 says it was.
SCHEMA_V31 = """
    ALTER TABLE run_skills ADD COLUMN served INTEGER NOT NULL DEFAULT 0;
"""

# How a dataclass of the brick lies in its table: each field is the column of its name, but for these (renamed), and a party (an
# `Owner`, a `Caller`) is two columns, `<column>_kind` and `<column>_ref`. `_row` writes a row from it, `_load` reads it back.
_COLUMN = {"session": "session_id", "run": "run_id", "requested_by": "by", "by": "sender"}
_PARTY: dict[str, type[Owner] | type[Caller]] = {"owner": Owner, "requester": Caller, "requested_by": Caller, "by": Caller, "actor": Caller}
_LIVE = "('starting', 'running')"
# What a read says of a session besides its row, joined once each: the messages that wait for it (`w`, grouped once for the whole
# statement: few wait at once), its last run (`r`), and the last message a run of it read (`h`).
_WAITING = (
    "WITH w AS MATERIALIZED (SELECT session_id, COUNT(*) AS n, MIN(at) AS since FROM messages WHERE state = 'pending' GROUP BY session_id)"
)
_NOW = (
    " LEFT JOIN w ON w.session_id = s.id"
    " LEFT JOIN runs r ON r.rowid = (SELECT x.rowid FROM runs x WHERE x.session_id = s.id ORDER BY x.n DESC LIMIT 1)"
    " LEFT JOIN messages h ON h.id = (SELECT MAX(x.id) FROM messages x WHERE x.session_id = s.id AND x.state = 'delivered')"
)
_OWNER = " LEFT JOIN sessions o ON s.owner_kind = 'session' AND o.id = s.owner_ref"
_LISTED = (
    f"{_WAITING} SELECT s.*, (SELECT COUNT(*) FROM runs x WHERE x.session_id = s.id) AS n_runs,"
    " COALESCE(w.n, 0) AS n_pending, COALESCE(w.since, '') AS pending_since,"
    " (SELECT COUNT(*) FROM sessions c WHERE c.owner_kind = 'session' AND c.owner_ref = s.id AND c.archived_at IS NULL) AS n_sub_sessions,"
    " k.state AS ask_state, a.status AS ask_status, a.result AS ask_result,"
    " r.result AS last_result, r.missing AS last_missing, r.status AS last_status, r.rate_limits AS last_rate_limits,"
    " r.ended_at AS last_ended_at, h.sender_kind AS heard_kind, h.sender_ref AS heard_ref,"
    " COALESCE(o.name, '') AS owner_name, COALESCE(q.name, '') AS requester_name"
)
# Beside them, who asked for it, and of a session that leaves the request of its last run (`k`) and the run that read it (`a`).
_SHOWN = (
    f"{_OWNER} LEFT JOIN sessions q ON s.requester_kind = 'session' AND q.id = s.requester_ref{_NOW}"
    " LEFT JOIN messages k ON k.id = s.last_ask LEFT JOIN runs a ON a.id = k.run_id"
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
_SEARCHED = ("s.name", "s.id", "s.cwd", "s.role", "s.thread", "s.owner_kind", "o.name")


def _shown(places: Mapping[str, str]) -> tuple[str, list[Any]]:
    """The SQL of a session's folder as the views show it (its key resolved with `places`, `{root: folder}`), and its parameters: what
    a search reads, besides the key, so that the path the console draws finds the session (`places.located`, in SQL)."""
    sql, args = "'/' || substr(s.cwd, 7)", []
    whens = [f"WHEN substr(s.cwd, 1, 6) = 'local:' THEN {sql}"]
    for name, folder in places.items():
        whens.append(f"WHEN substr(s.cwd, 1, {len(name) + 1}) = ? THEN rtrim(? || '/' || substr(s.cwd, {len(name) + 2}), '/')")
        args += [f"{name}:", folder]
    return "CASE " + " ".join(whens) + " ELSE s.cwd END", args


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
    places: Mapping[str, str] | None = None,
    named: tuple[Owner, ...] = (),
) -> tuple[str, list[Any]]:
    """The sessions these arguments keep, as what follows `FROM sessions s`, and its parameters; a search alone reads who owns them."""
    owner_name = ""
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
        terms.append(f"(s.owner_kind, s.owner_ref) IN {PAIRS}")  # one parameter: a chain of ORs stops at 1000
        args.append(pairs(owners))
    if roots:
        terms.append("s.owner_kind != 'session'")
    if archived is not None:
        terms.append("s.archived_at IS NOT NULL" if archived else "s.archived_at IS NULL")
    if text := query.strip().lower():
        like = "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        shown, shown_args = _shown(places or {})
        columns = [(c, []) for c in _SEARCHED] + [(shown, shown_args)]
        terms.append(
            "("
            + " OR ".join(
                [*(f"LOWER(COALESCE({c}, '')) LIKE ? ESCAPE '\\'" for c, _ in columns), f"(s.owner_kind, s.owner_ref) IN {PAIRS}"]
            )
            + ")"
        )
        for _, bound in columns:
            args += [*bound, like]
        args.append(pairs(named))
        owner_name = _OWNER
    return owner_name + (" WHERE " + " AND ".join(terms) if terms else ""), args


def _row(obj: DataclassInstance) -> dict[str, Any]:
    row: dict[str, Any] = {}
    for f in fields(obj):
        value, column = getattr(obj, f.name), _COLUMN.get(f.name, f.name)
        if f.name in _PARTY:
            row[f"{column}_kind"], row[f"{column}_ref"] = value.kind, value.ref
        elif not (f.name == "id" and value is None):
            row[column] = value
    return row


@cache
def _plan(cls: type[DataclassInstance]) -> tuple[tuple[str, str, type[Owner] | type[Caller] | None], ...]:
    """What `_load` reads for each field of `cls`: its name, its column and, for a party, how it is built; worked out once per class."""
    return tuple((f.name, _COLUMN.get(f.name, f.name), _PARTY.get(f.name)) for f in fields(cls))


def _load[T: DataclassInstance](cls: type[T], r: sqlite3.Row) -> T:
    return cls(**{n: party(r[f"{c}_kind"], r[f"{c}_ref"]) if party else r[c] for n, c, party in _plan(cls)})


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

    def in_transaction(self) -> bool:
        return self._db.in_transaction

    def transaction(self) -> AbstractContextManager[None]:
        """One write transaction on the ledger (BEGIN IMMEDIATE): what is read inside is not changed by another process before the
        commit, and everything written is kept whole, or not at all."""
        return self._ledger.transaction()

    def session(self, key: str) -> SessionEntry | None:
        """One session by uuid, else by name (the one not archived, else the newest that carried it, picked as `held` picks its own), else
        by a unique uuid prefix of `MIN_PREFIX` characters or more. None when nothing matches or the prefix is ambiguous."""
        row = self._db.execute("SELECT * FROM sessions WHERE id=?", (key,)).fetchone()
        if row is None and key:
            row = self._db.execute(
                "SELECT * FROM sessions WHERE name=? ORDER BY archived_at IS NOT NULL, started_at DESC, rowid DESC LIMIT 1", (key,)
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

    def recast(self, role: str, to: str) -> int:
        """Every session of `role` (archived ones too) now in role `to`: how many. In the transaction the caller holds open."""
        return self._db.execute("UPDATE sessions SET role=? WHERE role=?", (to, role)).rowcount

    def named(self, name: str) -> SessionEntry | None:
        """The session not archived that carries exactly this name: never a uuid, never a prefix."""
        row = self._db.execute("SELECT * FROM sessions WHERE name=? AND archived_at IS NULL", (name,)).fetchone()
        return _load(SessionEntry, row) if row else None

    def names(self, ids: Iterable[str]) -> dict[str, tuple[str, str]]:
        """The name and the owner's key (`kernel.caller.key`) of each of these session ids that exists (the others are left out)."""
        rows = self._db.execute(
            "SELECT id, name, owner_kind, owner_ref FROM sessions WHERE id IN (SELECT value FROM json_each(?))",
            (json.dumps(sorted(set(ids))),),
        )
        return {id: (name, party_key(Owner(kind, ref))) for id, name, kind, ref in rows}

    def ends(self, messages: Iterable[Message]) -> dict[tuple[str, int], tuple[Run, SessionEntry]]:
        """The runs whose end these messages tell (`Message.ended`), each with its session, by the session's id and the run's number."""
        found = {}
        for ref, n in sorted({(m.by.ref, m.ended) for m in messages if m.ended}):
            s = self.session(ref)
            row = self._db.execute("SELECT * FROM runs WHERE session_id=? AND n=?", (ref, n)).fetchone()
            if s is not None and row:
                found[ref, n] = (_load(Run, row), s)
        return found

    def sent(self, ids: Iterable[str]) -> list[tuple[Message, str]]:
        """The messages these sessions sent, in the ledger's order, each with the name of the session it was told to. By `messages_sender`."""
        rows = self._db.execute(
            "SELECT m.*, s.name AS to_name FROM messages m JOIN sessions s ON s.id = m.session_id"
            " WHERE m.sender_kind = 'session' AND m.sender_ref IN (SELECT value FROM json_each(?)) ORDER BY m.id",
            (json.dumps(sorted(set(ids))),),
        )
        return [(_load(Message, r), r["to_name"]) for r in rows]

    def family(self, root: str, limit: int, under: Mapping[str, str] = {}) -> tuple[list[SessionEntry], list[Run], list[Message]]:
        """The sessions below `root`, itself included (those whose owner is a session, recursively, and those `under` draws below one: session id to the id it hangs from), at most `limit` of them, the nearest
        first; their runs, and every message told to one of them in the ledger's order. One recursive query, three reads, no write."""
        found = [
            _load(SessionEntry, r)
            for r in self._db.execute(
                "WITH RECURSIVE t(id, depth) AS (SELECT id, 0 FROM sessions WHERE id=?"
                " UNION SELECT s.id, t.depth+1 FROM t CROSS JOIN sessions s ON (s.owner_kind='session' AND s.owner_ref=t.id)"
                " OR s.id IN (SELECT key FROM json_each(?) WHERE value=t.id) WHERE t.depth < 64)"
                " SELECT s.* FROM t CROSS JOIN sessions s ON s.id=t.id ORDER BY t.depth, s.started_at, s.id LIMIT ?",
                (root, json.dumps(under), limit),
            )
        ]
        ids = json.dumps([s.id for s in found])
        in_tree = "session_id IN (SELECT value FROM json_each(?))"
        runs = [_load(Run, r) for r in self._db.execute(f"SELECT * FROM runs WHERE {in_tree} ORDER BY session_id, n", (ids,))]
        said = [_load(Message, r) for r in self._db.execute(f"SELECT * FROM messages WHERE {in_tree} ORDER BY id", (ids,))]
        return found, runs, said

    def families(self, roots: Iterable[str], limit: int) -> dict[str, tuple[list[SessionEntry], list[Run]]]:
        """For each of these root sessions, the sessions below it, itself included (those whose owner is a session, recursively), at
        most `limit` of them, the nearest first, and their runs: `family` for many roots, one recursive query and one for the runs,
        no message, no write."""
        rows = self._db.execute(
            "WITH RECURSIVE t(root, id, depth) AS (SELECT id, id, 0 FROM sessions WHERE id IN (SELECT value FROM json_each(?))"
            " UNION SELECT t.root, s.id, t.depth+1 FROM t CROSS JOIN sessions s ON s.owner_kind='session' AND s.owner_ref=t.id"
            " WHERE t.depth < 64)"
            " SELECT t.root AS root_id, s.* FROM t CROSS JOIN sessions s ON s.id=t.id ORDER BY t.root, t.depth, s.started_at, s.id",
            (json.dumps(sorted(set(roots))),),
        ).fetchall()
        found: dict[str, list[SessionEntry]] = {}
        for r in rows:
            if len(mine := found.setdefault(r["root_id"], [])) < limit:
                mine.append(_load(SessionEntry, r))
        every = [s.id for mine in found.values() for s in mine]
        runs: dict[str, list[Run]] = {}
        for r in self._db.execute(
            "SELECT * FROM runs WHERE session_id IN (SELECT value FROM json_each(?)) ORDER BY session_id, n", (json.dumps(every),)
        ):
            runs.setdefault(r["session_id"], []).append(_load(Run, r))
        return {root: (mine, [r for s in mine for r in runs.get(s.id, ())]) for root, mine in found.items()}

    def name_taken(self, name: str) -> bool:
        """A session not archived carries this name."""
        return self._db.execute("SELECT 1 FROM sessions WHERE name=? AND archived_at IS NULL", (name,)).fetchone() is not None

    def save_session(self, s: SessionEntry) -> None:
        self._db.execute(*_insert("sessions", _row(s), upsert=True))

    def hold(self, s: SessionEntry, code: str, why: str, at: str) -> SessionEntry:
        """What holds `s` now (`barriers.Held`; empty: nothing), written only when it is not what its row says: a pass that finds the same
        admission again, same code and same why, writes nothing and keeps its date (`at` is when this wording began: a why that changes, as a spend or a
        reading does, dates it anew). The entry as it is now."""
        if (s.hold_code, s.hold_why) == (code, why):
            return s
        self._db.execute("UPDATE sessions SET hold_code=?, hold_why=?, hold_at=? WHERE id=?", (code, why, at, s.id))
        return replace(s, hold_code=code, hold_why=why, hold_at=at)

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
        places: Mapping[str, str] | None = None,
        named: tuple[Owner, ...] = (),
        sort: str = "started",
        asc: bool = False,
        limit: int = 0,
        offset: int = 0,
    ) -> list[Listed]:
        """Sessions as a read shows them, newest first, in one query. Each argument given narrows the list: `status` is one status,
        `statuses` any of several; `owners` any of several; `archived` True or False keeps only the archived or the other ones; `query`
        is a text searched in the name, id, folder, role, thread and owner (case ignored), the sessions of the owners `named` found with it; `roots` keeps the roots of their trees (no
        session owns them). `sort` is a key of `SORTS`, descending unless `asc`, the newest first among equals. `limit` caps the count
        (0: all) after `offset` skipped some. Each says what its tree does and costs (`trees`). The page is cut on the keys alone: a row
        is some 4 KB, and the rest is read of the sessions it shows."""
        where, args = _where(id, status, statuses, owner, role, thread, archived, query, roots, owners, places, named)
        newest = "" if sort == "started" else ", s.started_at DESC"  # said twice, SQLite would sort what an index gives in order
        order = f" ORDER BY {SORTS[sort]} {'ASC' if asc else 'DESC'}{newest}, s.rowid DESC"
        page = ""
        if limit or offset:
            page = f"{order} LIMIT ? OFFSET ?"
            args += [limit or -1, offset]  # SQLite wants a LIMIT before an OFFSET: -1 is none
        rows = self._db.execute(
            f"{_LISTED} FROM (SELECT s.rowid AS k FROM sessions s{where}{page}) p CROSS JOIN sessions s ON s.rowid = p.k{_SHOWN}{order}",
            args,
        ).fetchall()
        trees = self.trees({r["id"]: r["cost_usd"] for r in rows})
        return [
            Listed(
                _load(SessionEntry, r),
                runs=r["n_runs"],
                pending=r["n_pending"],
                said=bool(r["last_result"]),
                pending_since=r["pending_since"],
                sub_sessions=r["n_sub_sessions"],
                leaving=leaving(r["last_ask"], r["ask_state"] or "", r["ask_status"] or "", r["ask_result"] or ""),
                owner_name=r["owner_name"],
                requester_name=r["requester_name"],
                failure=r["last_result"] if r["last_missing"] else "",
                heard=party_key(Owner(r["heard_kind"], r["heard_ref"])) if r["heard_kind"] else "",
                last_said="" if r["last_missing"] else clipped_title(r["last_result"] or "", SAID_MAX),
                cut_at=(r["last_ended_at"] or "")
                if cut_by_quota(r["last_status"] or "", r["last_rate_limits"] or "", r["last_missing"] or "")
                else "",
                tree_active=trees[r["id"]][0],
                tree_pending=trees[r["id"]][1],
                tree_cost=trees[r["id"]][2],
            )
            for r in rows
        ]

    def states(self, ids: Iterable[str]) -> dict[str, SessionState]:
        """The sessions of these ids, by id, as a brick above reads what works and what waits (`SessionState`): no entry, no counts of
        runs, no names. One read of the sessions by their key, only the columns it shows, then one of the trees."""
        found = sorted({*ids})
        if not found:
            return {}
        rows = self._db.execute(
            f"{_WAITING} SELECT s.id, s.name, s.owner_kind, s.owner_ref, s.role, s.status, s.started_at, s.ended_at, s.archived_at, s.title,"
            " s.cost_usd, s.hold_code, s.hold_why, s.hold_at, COALESCE(w.n, 0), COALESCE(w.since, ''),"
            " r.result, r.missing, r.status, r.rate_limits, r.started_at, r.ended_at, h.sender_kind, h.sender_ref"
            f" FROM json_each(?) j CROSS JOIN sessions s ON s.id = j.value{_NOW}",
            (json.dumps(found),),
        ).fetchall()
        trees = self.trees({r[0]: r[10] for r in rows})
        states = {}
        for r in rows:
            id, name, kind, ref, role, status, started_at, ended_at, archived_at, title, _, held, held_why, held_at, pending, since = r[:16]
            result, missing, run_status, limits, run_started_at, run_ended_at, heard_kind, heard_ref = r[16:]
            active, queued, cost = trees[id]
            states[id] = SessionState(
                id=id,
                name=name,
                owner=party_key(Owner(kind, ref)),
                role=role,
                status=status,
                started_at=started_at,
                ended_at=ended_at,
                archived=archived_at is not None,
                pending=pending,
                pending_since=since,
                tree_active=active,
                tree_pending=queued,
                tree_cost_usd=cost,
                failure=result if missing else "",
                cut_at=(run_ended_at or "") if cut_by_quota(run_status or "", limits or "", missing or "") else "",
                label=name,
                result=result or "",
                heard=party_key(Owner(heard_kind, heard_ref)) if heard_kind else "",
                held=held,
                held_why=held_why,
                held_at=held_at,
                run_started_at=run_started_at or "",
                run_ended_at=run_ended_at,
                title=title,
            )
        return states

    def trees(self, costs: Mapping[str, float]) -> dict[str, tuple[int, int, float]]:
        """What the tree of each of these sessions (its id to its own cost) does and costs: how many sessions below it (archived ones too)
        are in a run, how many have a message waiting for a place, and what the whole tree cost, itself included. One recursive query,
        from those alone that have a session below them: the others are their whole tree."""
        if not costs:
            return {}
        rows = self._db.execute(
            "WITH RECURSIVE t(root, id, depth) AS (SELECT DISTINCT owner_ref, owner_ref, 0 FROM sessions"
            " WHERE owner_kind='session' AND owner_ref IN (SELECT value FROM json_each(?))"
            " UNION SELECT t.root, s.id, t.depth+1 FROM t CROSS JOIN sessions s ON s.owner_kind='session' AND s.owner_ref=t.id WHERE t.depth < 64)"
            f" SELECT t.root, SUM(t.depth > 0 AND s.status IN {_LIVE}) AS active,"
            " SUM(t.depth > 0 AND EXISTS (SELECT 1 FROM messages m WHERE m.session_id = s.id AND m.state = 'pending')) AS pending,"
            " SUM(s.cost_usd) AS cost"
            " FROM t CROSS JOIN sessions s ON s.id=t.id GROUP BY t.root",
            (json.dumps([*costs]),),
        )
        alone = {id: (0, 0, round(cost, 6)) for id, cost in costs.items()}
        return alone | {r["root"]: (int(r["active"]), int(r["pending"]), round(float(r["cost"]), 6)) for r in rows}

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
        places: Mapping[str, str] | None = None,
        named: tuple[Owner, ...] = (),
    ) -> int:
        """How many sessions `listed` would find with the same arguments, whatever its limit and offset."""
        where, args = _where("", status, statuses, owner, role, thread, archived, query, roots, owners, places, named)
        return int(self._db.execute(f"SELECT COUNT(*) FROM sessions s{where}", args).fetchone()[0])

    def owners(self) -> list[str]:
        """Every owner that holds a session, once."""
        return [f"{r[0]}:{r[1]}" for r in self._db.execute("SELECT DISTINCT owner_kind, owner_ref FROM sessions WHERE owner_ref != ''")]

    def by_status(self) -> dict[str, int]:
        """How many sessions not archived are in each status (a status nobody is in is left out)."""
        rows = self._db.execute("SELECT status, COUNT(*) FROM sessions WHERE archived_at IS NULL GROUP BY status ORDER BY status")
        return {r[0]: int(r[1]) for r in rows}

    def spent(self, since: str, runner: str = "") -> float:
        """What the runs of the sessions at this runner ('' the hub's own) started at or after `since` cost, in dollars (a run that has not said yet counts for nothing)."""
        # the runs of the period by `runs_started`, then each one's session (CROSS JOIN fixes the order), not every session of the runner
        # first; and no session at all while none was ever given to another runner, for every run is the hub's then
        alone = not runner and self._db.execute("SELECT 1 FROM sessions WHERE runner > '' LIMIT 1").fetchone() is None
        sql = "SELECT COALESCE(SUM(r.cost_usd), 0) FROM runs r"
        if alone:
            return float(self._db.execute(f"{sql} WHERE r.started_at >= ?", (since,)).fetchone()[0])
        sql += " CROSS JOIN sessions s ON s.id = r.session_id WHERE r.started_at >= ? AND s.runner = ?"
        return float(self._db.execute(sql, (since, runner)).fetchone()[0])

    def ceiling_cap(self, runner: str = "") -> int | None:
        """The cap on the runs of this runner that was set, or None: the environment's (the hub's), or 4."""
        row = self._db.execute("SELECT cap FROM session_ceilings WHERE runner = ?", (runner,)).fetchone()
        return None if row is None else row[0]

    def set_ceiling_cap(self, cap: int | None, runner: str = "", by: str = "", at: str = "") -> None:
        self._db.execute(
            "INSERT INTO session_ceilings (runner, cap, set_by, set_at) VALUES (?, ?, ?, ?)"
            " ON CONFLICT(runner) DO UPDATE SET cap = excluded.cap, set_by = excluded.set_by, set_at = excluded.set_at",
            (runner, cap, by, at),
        )

    def ceiling_budget(self, runner: str = "") -> tuple[float, Period] | None:
        """The budget that was set for this runner, in dollars over its sliding period, or None: no budget."""
        row = self._db.execute("SELECT budget_usd, budget_period FROM session_ceilings WHERE runner = ?", (runner,)).fetchone()
        return None if row is None or row[0] is None else (row[0], cast(Period, row[1]))

    def set_ceiling_budget(self, budget: tuple[float, str] | None, runner: str = "", by: str = "", at: str = "") -> None:
        usd, period = budget or (None, None)
        self._db.execute(
            "INSERT INTO session_ceilings (runner, budget_usd, budget_period, set_by, set_at) VALUES (?, ?, ?, ?, ?)"
            " ON CONFLICT(runner) DO UPDATE SET budget_usd = excluded.budget_usd, budget_period = excluded.budget_period,"
            " set_by = excluded.set_by, set_at = excluded.set_at",
            (runner, usd, period, by, at),
        )

    def ceilings_signed(self, runner: str = "") -> tuple[str, str]:
        """Who last set this runner's ceilings, and when (`''`, `''`: never)."""
        row = self._db.execute("SELECT set_by, set_at FROM session_ceilings WHERE runner = ?", (runner,)).fetchone()
        return ("", "") if row is None else (row[0], row[1])

    def runs(self, session: str) -> list[Run]:
        """The runs of a session, oldest first."""
        return [_load(Run, r) for r in self._db.execute("SELECT * FROM runs WHERE session_id=? ORDER BY n", (session,))]

    def run(self, id: str) -> Run | None:
        row = self._db.execute("SELECT * FROM runs WHERE id=?", (id,)).fetchone()
        return _load(Run, row) if row else None

    def live_run_of(self, token_hash: str) -> Run | None:
        """The live run whose token has this hash, or None (unknown, or over)."""
        row = self._db.execute(f"SELECT * FROM runs WHERE token_hash=? AND status IN {_LIVE}", (token_hash,)).fetchone()
        return _load(Run, row) if row else None

    def live_runs(self) -> list[Run]:
        """Every live run of the ledger, oldest first."""
        return [_load(Run, r) for r in self._db.execute(f"SELECT * FROM runs WHERE status IN {_LIVE} ORDER BY started_at, id")]

    def count_live_runs(self, runner: str = "") -> int:
        """The live runs of the sessions at this runner ('' the hub's own): what a cap counts."""
        sql = f"SELECT COUNT(*) FROM runs r JOIN sessions s ON s.id = r.session_id WHERE r.status IN {_LIVE} AND s.runner = ?"
        return int(self._db.execute(sql, (runner,)).fetchone()[0])

    def last_rate_limits(self, runner: str = "") -> Run | None:
        """The run of a session at this runner ('' the hub's own) that read the account's rate limits last, or None when none has. CROSS JOIN
        fixes the order: the newest runs by `runs_rate_limits_at`, the first whose session is at the runner, not every session of the runner."""
        row = self._db.execute(
            "SELECT r.* FROM runs r CROSS JOIN sessions s ON s.id = r.session_id WHERE r.rate_limits_at IS NOT NULL AND s.runner = ?"
            " ORDER BY r.rate_limits_at DESC, r.id DESC LIMIT 1",
            (runner,),
        ).fetchone()
        return _load(Run, row) if row else None

    def save_run(self, r: Run) -> None:
        self._db.execute(*_insert("runs", _row(r), upsert=True))

    def keep_instructions(self, digest: str, persona: str, text: str) -> None:
        """The text a run was given, once by fingerprint."""
        self._db.execute("INSERT OR IGNORE INTO instructions VALUES (?, ?, ?)", (digest, persona, text))

    def instructions(self, digest: str | None) -> tuple[str, str]:
        """The persona and the text kept under a fingerprint; empty when none (nothing given, or never kept)."""
        row = self._db.execute("SELECT persona, text FROM instructions WHERE digest=?", (digest,)).fetchone() if digest else None
        return (row["persona"], row["text"]) if row else ("", "")

    def runs_to_read(self, role: str) -> tuple[list[Run], list[Run]]:
        """The runs of the sessions of `role` (all of them when empty) whose skills are to be read: those ended and not yet kept, then the
        live ones (never kept)."""
        rows = self._db.execute(
            "SELECT r.* FROM runs r JOIN sessions s ON s.id=r.session_id LEFT JOIN run_skills k ON k.run_id=r.id"
            " WHERE (?='' OR s.role=?) AND (r.status IN " + _LIVE + " OR k.run_id IS NULL) ORDER BY r.started_at, r.id",
            (role, role),
        )
        runs = [_load(Run, r) for r in rows]
        return [r for r in runs if not r.live], [r for r in runs if r.live]

    def runs_without_skills(self, before: str, limit: int) -> list[Run]:
        """The latest runs ended before `before` whose skills were never kept, or stopped and whose servers never were."""
        rows = self._db.execute(
            "SELECT r.* FROM runs r LEFT JOIN run_skills k ON k.run_id=r.id WHERE (k.run_id IS NULL OR r.status='stopped' AND k.served=0)"
            " AND r.status NOT IN " + _LIVE + " AND r.ended_at < ? ORDER BY r.started_at DESC, r.id DESC LIMIT ?",
            (before, limit),
        )
        return [_load(Run, r) for r in rows]

    def calls(self, day: str) -> list[tuple[str, str, dict[str, int], dict[str, int]]]:
        """The runs started on `day` that called something: `(session, start, skills, servers)`, oldest first."""
        rows = self._db.execute(
            "SELECT r.session_id, r.started_at, COALESCE(k.skills, '{}') AS skills,"
            " (SELECT json_group_object(x.server, x.ok + x.ko) FROM run_servers x WHERE x.run_id=r.id AND x.ok + x.ko > 0) AS servers"
            " FROM runs r LEFT JOIN run_skills k ON k.run_id=r.id WHERE r.started_at >= ? AND r.started_at < ? ORDER BY r.started_at, r.id",
            (day, day + "U"),  # every time of the day: `T…` sorts before `U`
        )
        found = [(r["session_id"], r["started_at"], json.loads(r["skills"]), json.loads(r["servers"])) for r in rows]
        return [f for f in found if f[2] or f[3]]

    def keep_run_skills(self, kept: Iterable[tuple[str, dict[str, int]]]) -> None:
        """Keep what runs called, once: a run already kept stays as it was."""
        self._db.executemany(
            "INSERT OR IGNORE INTO run_skills(run_id, skills) VALUES (?, ?)", [(run, json.dumps(skills)) for run, skills in kept]
        )

    def mark_served(self, runs: Iterable[str]) -> None:
        """What these stopped runs said of each MCP server is kept: their streams are not read again."""
        self._db.executemany("UPDATE run_skills SET served=1 WHERE run_id=?", [(run,) for run in runs])

    def kept_skills(self, role: str) -> list[tuple[str, int, str]]:
        """The skills kept for the runs of `role` (all when empty): `(name, calls, start of the run of the last call)`."""
        rows = self._db.execute(
            "SELECT j.key AS name, SUM(j.value) AS calls, MAX(r.started_at) AS last FROM run_skills k"
            " JOIN runs r ON r.id=k.run_id JOIN sessions s ON s.id=r.session_id, json_each(k.skills) j"
            " WHERE (?='' OR s.role=?) GROUP BY j.key ORDER BY j.key",
            (role, role),
        )
        return [(r["name"], r["calls"], r["last"]) for r in rows]

    def keep_run_servers(
        self, run: str, seen: Iterable[tuple[str, str, int, int, bool | None]], tools: Iterable[tuple[str, str, int, int]] = ()
    ) -> None:
        """What a run that has ended said of each server, `(server, status, ok, ko, given)`, and of each tool, `(server, tool, ok, ko)`;
        written once, with its end, and the run says it kept the detail (`runs.tools`, V26)."""
        self._db.executemany(
            "INSERT OR REPLACE INTO run_servers(run_id, server, status, ok, ko, given) VALUES (?, ?, ?, ?, ?, ?)",
            [(run, sv, st, ok, ko, None if g is None else int(g)) for sv, st, ok, ko, g in seen],
        )
        self._db.executemany(
            "INSERT OR REPLACE INTO run_tools(run_id, server, tool, ok, ko) VALUES (?, ?, ?, ?, ?)", [(run, *t) for t in tools]
        )
        self._db.execute("UPDATE runs SET tools = 1 WHERE id = ?", (run,))

    def server_days(self, server: str, first: str) -> list[tuple[str, int, int]]:
        """The calls of `server`, `(day, ok, ko)`, of the ended runs that started on or after the day `first`: the days that had one."""
        rows = self._db.execute(
            "SELECT substr(r.started_at, 1, 10) AS day, SUM(x.ok) AS ok, SUM(x.ko) AS ko FROM run_servers x JOIN runs r ON r.id = x.run_id"
            " WHERE x.server = ? AND substr(r.started_at, 1, 10) >= ? GROUP BY day ORDER BY day",
            (server, first),
        )
        return [(r["day"], r["ok"], r["ko"]) for r in rows]

    def server_tools(self, server: str, first: str) -> list[tuple[str, str, int, int, str]]:
        """What the runs that kept the detail called of `server`, `(tool, role, ok, ko, last)` by tool and role, `last` the start of the
        last run, among the runs that started on or after the day `first`."""
        rows = self._db.execute(
            "SELECT t.tool, s.role, SUM(t.ok) AS ok, SUM(t.ko) AS ko, MAX(r.started_at) AS last FROM run_tools t"
            " JOIN runs r ON r.id = t.run_id JOIN sessions s ON s.id = r.session_id"
            " WHERE t.server = ? AND substr(r.started_at, 1, 10) >= ? GROUP BY t.tool, s.role ORDER BY t.tool, s.role",
            (server, first),
        )
        return [(r["tool"], r["role"], r["ok"], r["ko"], r["last"]) for r in rows]

    def server_before(self, server: str, first: str) -> tuple[int, int]:
        """The calls of `server` in the runs that kept no detail (`runs.tools` NULL), `(ok, ko)`, from the day `first`."""
        row = self._db.execute(
            "SELECT COALESCE(SUM(x.ok), 0), COALESCE(SUM(x.ko), 0) FROM run_servers x JOIN runs r ON r.id = x.run_id"
            " WHERE x.server = ? AND r.tools IS NULL AND substr(r.started_at, 1, 10) >= ?",
            (server, first),
        ).fetchone()
        return (row[0], row[1])

    def tools_since(self) -> str:
        """The end of the first run that kept the detail of its tools: where it starts ("" when none did)."""
        row = self._db.execute("SELECT MIN(ended_at) FROM runs WHERE tools = 1").fetchone()
        return row[0] or ""

    def servers_seen(self, roles: Sequence[str], since: str) -> list[sqlite3.Row]:
        """What the runs of each of `roles` that ended after `since` said of each server, by `role`, server and `given`: the calls added
        up, the last run that said anything (`session`, `n`, `at`), the last that gave a verdict (`verdict`, `status`: `connected` when a
        call worked or `init` said so, `failed` when `init` said `failed` or `needs-auth` and no call worked, else none), whether the
        server was seen in the role's last strict run (`latest`), whether the role's last ended run was given it (`last_given`), and when
        the first of those runs to end did (`oldest`). One read for all the roles, from their sessions (`sessions_role`) to their ended
        runs, read once (`ended`), then once through what each said (`said`, a row for the runs with a verdict and one for the others):
        never a scan of the runs, nor of what they said. Among the runs of one second, the first kept speaks (`turn`)."""
        return self._db.execute(
            "WITH ended AS MATERIALIZED (SELECT s.role, r.id, r.session_id, r.n, r.started_at, r.ended_at, r.servers,"
            " r.started_at || r.id AS place FROM sessions s CROSS JOIN runs r ON r.session_id = s.id"
            f" WHERE s.role IN (SELECT value FROM json_each(:roles)) AND r.status NOT IN {_LIVE}),"
            " said AS MATERIALIZED (SELECT e.role, x.server, x.given, CASE WHEN x.ok > 0 OR x.status = 'connected' THEN 'connected'"
            " WHEN x.status IN ('failed', 'needs-auth') THEN 'failed' ELSE '' END AS verdict, x.status, SUM(x.ok) AS ok, SUM(x.ko) AS ko,"
            " MAX(unixepoch(e.started_at) * 1000000000 - x.rowid) AS turn, e.session_id AS session, e.n, e.started_at AS at"
            " FROM ended e CROSS JOIN run_servers x ON x.run_id = e.id WHERE e.ended_at > :since"
            " GROUP BY e.role, x.server, x.given, verdict <> ''),"
            " last AS MATERIALIZED (SELECT role, servers, MAX(place) FROM ended GROUP BY role),"
            " strict AS MATERIALIZED (SELECT role, id, MAX(place) FROM ended WHERE servers <> '' AND ended_at > :since GROUP BY role)"
            " SELECT g.role, g.server, g.given, SUM(g.ok) AS ok, SUM(g.ko) AS ko, MAX(g.turn), g.session, g.n, g.at,"
            " COALESCE(j.verdict, '') AS verdict, COALESCE(j.status, g.status) AS status,"
            " EXISTS (SELECT 1 FROM strict t CROSS JOIN run_servers y ON y.run_id = t.id AND y.server = g.server"
            " WHERE t.role = g.role AND y.given = 0) AS latest,"
            " EXISTS (SELECT 1 FROM last l, json_each(CASE WHEN l.servers = '' THEN '[]' ELSE l.servers END) e"
            " WHERE l.role = g.role AND e.value = g.server) AS last_given,"
            " (SELECT MIN(ended_at) FROM ended WHERE ended_at > :since) AS oldest"
            " FROM said g LEFT JOIN said j ON j.role = g.role AND j.server = g.server AND j.given IS g.given AND j.verdict <> ''"
            " GROUP BY g.role, g.server, g.given ORDER BY g.role, g.server, g.given",
            {"roles": json.dumps(sorted(set(roles))), "since": since},
        ).fetchall()

    def servers_mark(self) -> tuple[int, str]:
        """What `servers_seen` is made of beside its window, for next to nothing: how many runs have ended (what a run said of the servers
        is written as it ends, an ended run is never written again and none is ever deleted) and the role of each session (`recast` moves
        it), said with its row: the index gives the roles in their own order, where two sessions that swap theirs would change nothing."""
        ended, roles = self._db.execute(
            f"SELECT (SELECT COUNT(*) FROM runs) - (SELECT COUNT(*) FROM runs WHERE status IN {_LIVE}), json_group_array(role || ' ' || rowid) FROM sessions"
        ).fetchone()
        return int(ended), roles

    def save_run_models(self, run: str, served: Iterable[ModelUsage]) -> None:
        """What each model served of this run, written once it has ended (a second write replaces the first)."""
        self._db.execute("DELETE FROM run_models WHERE run_id=?", (run,))
        for u in served:
            self._db.execute("INSERT INTO run_models VALUES (?, ?, ?, ?, ?)", (run, u.model, u.cost_usd, u.input_tokens, u.output_tokens))

    def model_bases(self, session: str) -> dict[str, ModelUsage]:
        """The cumulative cost and tokens each model had at the end of the session's last run that named it (what the next run subtracts)."""
        rows = self._db.execute(
            "SELECT model, cost_usd, input_tokens, output_tokens FROM session_model_base WHERE session_id=?", (session,)
        )
        return {r["model"]: ModelUsage(r["model"], r["cost_usd"], r["input_tokens"], r["output_tokens"]) for r in rows}

    def save_model_bases(self, session: str, read: Iterable[ModelUsage]) -> None:
        """The cumulatives a run ended on, per model: the models it did not name keep theirs."""
        for u in read:
            self._db.execute(
                "INSERT INTO session_model_base VALUES (?, ?, ?, ?, ?) ON CONFLICT(session_id, model) DO UPDATE SET"
                " cost_usd = excluded.cost_usd, input_tokens = excluded.input_tokens, output_tokens = excluded.output_tokens",
                (session, u.model, u.cost_usd, u.input_tokens, u.output_tokens),
            )

    def recomputed_at(self, now: str) -> str | None:
        """When the ledger's costs were recomputed (the migration marks it, the first read here stamps it with `now`), or None: never."""
        row = self._db.execute("SELECT recomputed, recomputed_at FROM session_ceilings WHERE runner = ''").fetchone()
        if row is None or not row[0]:
            return None
        if row[1] is None:
            with self.transaction():  # read again inside: another process may have stamped it
                self._db.execute("UPDATE session_ceilings SET recomputed_at = ? WHERE runner = '' AND recomputed_at IS NULL", (now,))
                return str(self._db.execute("SELECT recomputed_at FROM session_ceilings WHERE runner = ''").fetchone()[0])
        return str(row[1])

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
            f" WHERE (s.owner_kind, s.owner_ref) IN {PAIRS}"
            " UNION SELECT s.id, t.depth+1 FROM t CROSS JOIN sessions s ON s.owner_kind='session' AND s.owner_ref=t.id WHERE t.depth < 64)"
            " SELECT r.*, s.model AS asked FROM (SELECT DISTINCT id FROM t) u CROSS JOIN sessions s ON s.id=u.id CROSS JOIN runs r ON r.session_id=s.id"
            " ORDER BY r.started_at, r.id",
            (pairs(owners),),
        )
        return [(_load(Run, r), r["asked"]) for r in rows]

    def runs_of(self, roots: list[str]) -> dict[str, list[tuple[str, int, str, float]]]:
        """For each root, the runs of the sessions of its tree (itself included, archived ones too) as (session, n, started_at, cost).
        One recursive query for every root; a session reached from two roots is in both."""
        found: dict[str, list[tuple[str, int, str, float]]] = {r: [] for r in roots}
        if not roots:
            return found
        rows = self._db.execute(
            "WITH RECURSIVE t(root, id, depth) AS (SELECT value, value, 0 FROM json_each(?)"
            " UNION SELECT t.root, s.id, t.depth+1 FROM t CROSS JOIN sessions s ON s.owner_kind='session' AND s.owner_ref=t.id"
            " WHERE t.depth < 64)"
            " SELECT t.root, r.session_id, r.n, r.started_at, COALESCE(r.cost_usd, 0.0) AS cost FROM t CROSS JOIN runs r ON r.session_id=t.id",
            (json.dumps(roots),),
        )
        for r in rows:
            found[r["root"]].append((r["session_id"], int(r["n"]), r["started_at"], float(r["cost"])))
        return found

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
        """The messages a run was to read, pending again (its launch failed); but the request of a session that leaves, asked once."""
        sql = (
            "UPDATE messages SET state='pending', run_id='', delivered_at=NULL WHERE run_id=? AND id NOT IN (SELECT last_ask FROM sessions)"
        )
        return self._db.execute(sql, (run,)).rowcount

    def count_pending(self, runner: str = "") -> int:
        """The messages that wait for a place at this runner ('' the hub's own)."""
        sql = "SELECT COUNT(*) FROM messages m JOIN sessions s ON s.id = m.session_id WHERE m.state='pending' AND s.runner = ?"
        return int(self._db.execute(sql, (runner,)).fetchone()[0])

    def cut(self) -> list[SessionEntry]:
        """The sessions not archived whose latest run was cut (`model.cut`: the quota's, failed with a refused window among its last
        reading of the rate limits; or the machine's sleep), whatever their status says, oldest first: those recorded before the status existed included."""
        sql = (  # from the failed runs: one scan of the runs, rather than a subquery per session
            "SELECT s.* FROM sessions s WHERE s.archived_at IS NULL AND s.id IN (SELECT r.session_id FROM runs r WHERE r.status='failed'"
            " AND r.missing='' AND (r.rate_limits LIKE '%\"rejected\"%' OR r.sleep_cut = 1)"
            " AND r.n=(SELECT MAX(n) FROM runs WHERE session_id=r.session_id)) ORDER BY s.started_at, s.id"
        )
        return [_load(SessionEntry, r) for r in self._db.execute(sql)]

    def waiting(self) -> list[SessionEntry]:
        """The sessions to wake, archived or not: a pending message and no live run (a held start has no run at all), oldest first."""
        sql = (  # from the pending messages (`messages_pending`), rather than from every session
            "SELECT s.* FROM sessions s WHERE s.id IN (SELECT session_id FROM messages WHERE state='pending')"
            f" AND NOT EXISTS (SELECT 1 FROM runs r WHERE r.session_id=s.id AND r.status IN {_LIVE}) ORDER BY s.started_at, s.id"
        )
        return [_load(SessionEntry, r) for r in self._db.execute(sql)]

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
