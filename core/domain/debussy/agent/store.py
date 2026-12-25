"""store: the Agent brick's table in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`), rows in and out as the
brick's dataclasses. It writes only its own tables, `assignments` (what an agent was born with) and `assignment_ended` (where its pass read the runs that ended up to). What its sessions say of it (how many, their
cost, whether all are archived) is read from Session's table in a join, never kept twice; its current session is Session's to pick
(`Sessions.held`).

    store.agent("lead-7")             # by `assignment:<id>`, or by name (the one not archived, else the newest)
    store.listed(owner=Owner("ticket", "12"), role="lead")   # newest first
    store.measured([1, 2])            # what the tree of each costs, and its runs: its sessions, theirs, its delegations'"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Iterable, Sequence
from contextlib import AbstractContextManager
from dataclasses import replace
from typing import Any

from debussy.agent.model import AssignmentEntry, Beneath, Listed, WorksFor
from debussy.kernel.caller import Caller, CallerKind, Owner
from debussy.kernel.sqlite import PAIRS, Ledger, pairs

# one entry of `schema.MIGRATIONS` each: a change of this table is a new constant here and a new entry at the end of that tuple, never an edit of an old one.
# The adoption of what was there (ADR 0028): each session owned by something of a brick above is given an agent born with its name, and owned by it. The one time a brick writes another's table: a line of the ledger's history, never a verb.
SCHEMA_V1 = """
    CREATE TABLE agents (
      id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, born_at TEXT NOT NULL, role TEXT NOT NULL,
      owner_kind TEXT NOT NULL CHECK (owner_kind GLOB '[a-z]*' AND owner_kind NOT IN ('engine', 'session', 'external')),
      owner_ref TEXT NOT NULL DEFAULT '',
      requester_kind TEXT NOT NULL CHECK (requester_kind IN ('director', 'session', 'engine')),
      requester_ref TEXT NOT NULL DEFAULT '',
      title TEXT NOT NULL DEFAULT '', model TEXT NOT NULL DEFAULT '', effort TEXT NOT NULL DEFAULT '', cwd TEXT NOT NULL DEFAULT '',
      brief TEXT NOT NULL DEFAULT '');
    CREATE INDEX agents_name ON agents(name);
    CREATE INDEX agents_owner ON agents(owner_kind, owner_ref);
    CREATE TEMP TABLE agents_adopted AS
      SELECT id AS session_id, ROW_NUMBER() OVER (ORDER BY started_at, id) AS agent_id FROM sessions
      WHERE owner_kind NOT IN ('session', 'director', 'external');
    INSERT INTO agents (id, name, born_at, role, owner_kind, owner_ref, requester_kind, requester_ref, title, model, effort, cwd)
      SELECT a.agent_id, s.name, s.started_at, s.role, s.owner_kind, s.owner_ref, s.requester_kind, s.requester_ref, s.title, s.model,
      s.effort, s.cwd FROM agents_adopted a JOIN sessions s ON s.id = a.session_id;
    UPDATE sessions SET owner_kind = 'agent',
      owner_ref = (SELECT CAST(a.agent_id AS TEXT) FROM agents_adopted a WHERE a.session_id = sessions.id)
      WHERE id IN (SELECT session_id FROM agents_adopted);
    DROP TABLE agents_adopted;
"""

SCHEMA_V2 = """
    ALTER TABLE agents ADD COLUMN args TEXT NOT NULL DEFAULT '';
"""

# An agent is an assignment (ADR 0042): the table and the kind of its owner take the new word. The only place the old word is still written.
SCHEMA_V3 = """
    ALTER TABLE agents RENAME TO assignments;
    DROP INDEX agents_name;
    DROP INDEX agents_owner;
    CREATE INDEX assignments_name ON assignments(name);
    CREATE INDEX assignments_owner ON assignments(owner_kind, owner_ref);
    UPDATE sessions SET owner_kind = 'assignment' WHERE owner_kind = 'agent';
    UPDATE assignments SET owner_kind = 'assignment' WHERE owner_kind = 'agent';
"""

# The agent an assignment was born of, resolved (ADR 0042, D2), as JSON (`identity.Agent.kept`); '' for one born before: its version is read from its `args`.
SCHEMA_V4 = """
    ALTER TABLE assignments ADD COLUMN agent TEXT NOT NULL DEFAULT '';
"""

# The threshold of the post an assignment was born at (ADR 0042, D6), in percent of its sessions' window; 0: its post says none.
SCHEMA_V5 = """
    ALTER TABLE assignments ADD COLUMN threshold INTEGER NOT NULL DEFAULT 0;
"""

SCHEMA_V6 = """
    ALTER TABLE assignments ADD COLUMN relief INTEGER NOT NULL DEFAULT 0;
"""

SCHEMA_V7 = """
    CREATE TABLE agent_proposals (
      id INTEGER PRIMARY KEY AUTOINCREMENT, agent TEXT NOT NULL, assignment INTEGER NOT NULL REFERENCES assignments(id),
      proposed_at TEXT NOT NULL, file TEXT NOT NULL, why TEXT NOT NULL, base TEXT NOT NULL DEFAULT '',
      decision TEXT NOT NULL DEFAULT '' CHECK (decision IN ('', 'accepted', 'refused')), decided_at TEXT NOT NULL DEFAULT '');
    CREATE INDEX agent_proposals_agent ON agent_proposals(agent);
"""

SCHEMA_V8 = """
    CREATE TABLE assignment_ended (id INTEGER PRIMARY KEY CHECK (id = 1), cursor INTEGER NOT NULL);
"""

# The thread an assignment was born with (ADR 0076, H6), opaque to the brick but for its own words. One born before has the one its name said, the last time a name is read, frozen here.
SCHEMA_V9 = """
    ALTER TABLE assignments ADD COLUMN thread TEXT NOT NULL DEFAULT '';
    UPDATE assignments SET thread = 'steward'
      WHERE owner_kind NOT IN ('director', 'assignment', 'session') AND (name = 'steward-' || owner_ref OR (substr(name, 1, length('steward-' || owner_ref || '.')) = 'steward-' || owner_ref || '.'
        AND substr(name, length('steward-' || owner_ref || '.') + 1) != '' AND substr(name, length('steward-' || owner_ref || '.') + 1) NOT GLOB '*[^0-9]*'));
    UPDATE assignments SET thread = 'stage:' || substr(name, length('stage-' || owner_ref || '-') + 1)
      WHERE owner_kind NOT IN ('director', 'assignment', 'session') AND substr(name, 1, length('stage-' || owner_ref || '-')) = 'stage-' || owner_ref || '-'
        AND length(name) > length('stage-' || owner_ref || '-');
    UPDATE assignments SET thread = 'task:' || substr(name, length('task-' || owner_ref || '-') + 1)
      WHERE owner_kind NOT IN ('director', 'assignment', 'session') AND substr(name, 1, length('task-' || owner_ref || '-')) = 'task-' || owner_ref || '-'
        AND substr(name, length('task-' || owner_ref || '-') + 1) != '' AND substr(name, length('task-' || owner_ref || '-') + 1) NOT GLOB '*[^0-9]*';
    UPDATE assignments SET thread = 'talk'
      WHERE owner_kind = 'director' AND (name = 'talk-' || role OR (substr(name, 1, length('talk-' || role || '.')) = 'talk-' || role || '.'
        AND substr(name, length('talk-' || role || '.') + 1) != '' AND substr(name, length('talk-' || role || '.') + 1) NOT GLOB '*[^0-9]*'));
    UPDATE assignments SET thread = 'about:' || CASE WHEN instr(name, '.') = 0 THEN substr(name, 7) ELSE substr(name, 7, instr(name, '.') - 7) END
      WHERE owner_kind = 'assignment' AND substr(name, 1, 6) = 'agent-' AND length(name) > 6 AND (instr(name, '.') = 0
        OR (instr(name, '.') > 7 AND substr(name, instr(name, '.') + 1) != '' AND substr(name, instr(name, '.') + 1) NOT GLOB '*[^0-9]*'));
"""

# Whether an assignment is read-only (ADR 0079), kept so that each launch goes on without the tools that write; 0 for every assignment born before.
SCHEMA_V10 = """
    ALTER TABLE assignments ADD COLUMN read_only INTEGER NOT NULL DEFAULT 0;
"""

# What an assignment was given to run on at its birth (`Kit`, ADR 0090), as JSON, in no harness's words: it replaces `args`, which stay read for the assignments of before.
SCHEMA_V11 = """
    ALTER TABLE assignments ADD COLUMN kit TEXT NOT NULL DEFAULT '';
"""

SCHEMA_V12 = """
    ALTER TABLE assignments ADD COLUMN outcome TEXT NOT NULL DEFAULT '';
"""

# A learning's proposal has no table any more (ADR 0042, D8, amended): earlier migrations that cite it apply before this one.
SCHEMA_V13 = "DROP TABLE agent_proposals;"

SCHEMA_V14 = "CREATE INDEX assignments_role ON assignments(role);"

SCHEMA_V15 = "ALTER TABLE assignments ADD COLUMN runner TEXT NOT NULL DEFAULT '';"

# A page of the assignments, the newest first, and the conversations of a thread, found without reading every row.
SCHEMA_V16 = """
    CREATE INDEX assignments_born ON assignments(born_at);
    CREATE INDEX assignments_thread ON assignments(thread);
"""

# The sessions of an assignment (`x`), by the index of their owner, which says which are archived and what each cost: no session is read.
_OWN = "s.owner_kind = 'assignment' AND s.owner_ref = CAST(x.id AS TEXT)"
_COST = f"(SELECT COALESCE(SUM(s.cost_usd), 0) FROM sessions s WHERE {_OWN})"
_LIVE = f"SELECT 1 FROM sessions s WHERE {_OWN} AND s.archived_at IS NULL"
# It is archived once it had sessions and none is left: one with no session yet is not.
_ARCHIVED = f"(EXISTS (SELECT 1 FROM sessions s WHERE {_OWN}) AND NOT EXISTS ({_LIVE}))"
_NEWEST = " ORDER BY x.born_at DESC, x.id DESC"
# The assignments of a page (their ids, `k`) as a read shows them: their sessions counted and summed, and the name of their owner, found by its
# primary key: `CAST(.. AS INTEGER)` reads a numeric prefix, so the text equality keeps only the canonical references.
_LISTED = f"""
    SELECT x.*,
      (SELECT COUNT(*) FROM sessions s WHERE {_OWN}) AS n_sessions, (SELECT COUNT(*) FROM ({_LIVE})) AS n_live, {_COST} AS cost,
      COALESCE(o.name, '') AS owner_name
    FROM ({{page}}) p CROSS JOIN assignments x ON x.id = p.k
    LEFT JOIN assignments o ON x.owner_kind = 'assignment' AND o.id = CAST(x.owner_ref AS INTEGER) AND CAST(o.id AS TEXT) = x.owner_ref
    {_NEWEST}"""
# The tree of each assignment given: `d` is MATERIALIZED and each recursive step puts the table on the left of a CROSS JOIN, so SQLite computes `d` once and reads through `(owner_kind, owner_ref)` instead of re-evaluating it for every row.
_TREE = """
    WITH RECURSIVE
      d(root, id, ref, depth) AS MATERIALIZED (SELECT value, value, CAST(value AS TEXT), 0 FROM json_each(?)
        UNION SELECT d.root, c.id, CAST(c.id AS TEXT), d.depth + 1 FROM d CROSS JOIN assignments c
          ON c.owner_kind = 'assignment' AND c.owner_ref = d.ref
        WHERE d.depth < 64),
      t(root, id, depth) AS (SELECT d.root, s.id, 0 FROM d CROSS JOIN sessions s ON s.owner_kind = 'assignment' AND s.owner_ref = d.ref
        UNION SELECT t.root, s.id, t.depth + 1 FROM t CROSS JOIN sessions s ON s.owner_kind = 'session' AND s.owner_ref = t.id WHERE t.depth < 64)"""


# From each assignment given, the ones above it, each owner that is an assignment followed up.
_ABOVE = """
    WITH RECURSIVE up(root, kind, ref, depth) AS (
        SELECT id, owner_kind, owner_ref, 0 FROM assignments WHERE id IN (SELECT value FROM json_each(?))
        UNION SELECT up.root, a.owner_kind, a.owner_ref, up.depth + 1 FROM up CROSS JOIN assignments a ON a.id = CAST(up.ref AS INTEGER)
        WHERE up.kind = 'assignment' AND up.depth < 64)
    SELECT up.root, a.role, a.owner_kind, a.owner_ref FROM up CROSS JOIN assignments a ON a.id = CAST(up.ref AS INTEGER)
    WHERE up.kind = 'assignment' ORDER BY up.root, up.depth"""


# The same shape as `_TREE`, from owners given as a JSON list of [root, kind, ref].
_REACH = """
    WITH RECURSIVE
      p(root, kind, ref) AS (SELECT json_extract(value, '$[0]'), json_extract(value, '$[1]'), json_extract(value, '$[2]') FROM json_each(?)),
      d(root, id, ref, parent, depth) AS MATERIALIZED (
        SELECT p.root, a.id, CAST(a.id AS TEXT), '', 0 FROM p CROSS JOIN assignments a ON a.owner_kind = p.kind AND a.owner_ref = p.ref
        UNION SELECT d.root, c.id, CAST(c.id AS TEXT), 'assignment:' || d.ref, d.depth + 1 FROM d CROSS JOIN assignments c
          ON c.owner_kind = 'assignment' AND c.owner_ref = d.ref
        WHERE d.depth < ?)"""


def _caller(kind: str, ref: str) -> Caller:
    k: CallerKind = "session" if kind == "session" else "engine" if kind == "engine" else "director"
    return Caller(k, ref)


def _entry(r: sqlite3.Row) -> AssignmentEntry:
    return AssignmentEntry(
        name=r["name"],
        born_at=r["born_at"],
        role=r["role"],
        owner=Owner(r["owner_kind"], r["owner_ref"]),
        requester=_caller(r["requester_kind"], r["requester_ref"]),
        title=r["title"],
        model=r["model"],
        effort=r["effort"],
        cwd=r["cwd"],
        brief=r["brief"],
        args=r["args"],
        kit=r["kit"],
        agent=r["agent"],
        threshold=r["threshold"],
        relief=bool(r["relief"]),
        thread=r["thread"],
        read_only=bool(r["read_only"]),
        runner=r["runner"],
        outcome=r["outcome"],
        id=r["id"],
    )


def _load(r: sqlite3.Row) -> Listed:
    return Listed(
        _entry(r),
        sessions=r["n_sessions"],
        live=r["n_live"],
        cost_usd=r["cost"],
        owner_name=r["owner_name"],
    )


class AssignmentStore:
    def __init__(self, ledger: Ledger):
        self._ledger = ledger
        self._db = ledger.db

    def in_transaction(self) -> bool:
        return self._db.in_transaction

    def transaction(self) -> AbstractContextManager[None]:
        """One write transaction on the ledger (BEGIN IMMEDIATE): what is read inside is not changed by another process before the
        commit, and everything written is kept whole, or not at all."""
        return self._ledger.transaction()

    def add(self, a: AssignmentEntry) -> AssignmentEntry:
        cur = self._db.execute(
            "INSERT INTO assignments (name, born_at, role, owner_kind, owner_ref, requester_kind, requester_ref, title, model, effort, cwd, brief,"
            " args, kit, agent, threshold, relief, thread, read_only, runner) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                a.name,
                a.born_at,
                a.role,
                a.owner.kind,
                a.owner.ref,
                a.requester.kind,
                a.requester.ref,
                a.title,
                a.model,
                a.effort,
                a.cwd,
                a.brief,
                a.args,
                a.kit,
                a.agent,
                a.threshold,
                int(a.relief),
                a.thread,
                int(a.read_only),
                a.runner,
            ),
        )
        return replace(a, id=cur.lastrowid)

    def set_outcome(self, id: int, outcome: str) -> None:
        """The outcome of a conversation written on its assignment (ADR 0092), in a transaction of its own."""
        with self.transaction():
            self._db.execute("UPDATE assignments SET outcome = ? WHERE id = ?", (outcome, id))

    def assignment(self, key: str) -> Listed | None:
        """By `assignment:<id>`, or by name: the agent of that name not archived, else the newest."""
        if key.startswith("assignment:"):
            ref = key.removeprefix("assignment:")
            found = self.listed(id=int(ref)) if ref.isdigit() else []
        else:
            found = self.listed(name=key, archived=None)
            found.sort(key=lambda x: x.archived)  # stable: the newest first among the not archived, then among the archived
        return found[0] if found else None

    def works_for(self, ids: Iterable[int]) -> dict[int, WorksFor]:
        """Whom each of these assignments works for, by its id, in one read of `assignments` alone; an unknown id is left out. One JSON
        parameter, so no limit of 999 variables."""
        given = json.dumps(sorted(ids))
        if given == "[]":
            return {}
        rows = self._db.execute(
            "SELECT id, role, owner_kind, owner_ref, thread, title, read_only FROM assignments WHERE id IN (SELECT value FROM json_each(?))",
            (given,),
        )
        return {
            id: WorksFor(role, Owner(kind, ref), thread, title, bool(read_only)) for id, role, kind, ref, thread, title, read_only in rows
        }

    def above(self, ids: Sequence[int]) -> dict[int, tuple[str, Owner]]:
        """For each of these assignments that another owns: the role of the one just above it, and the owner the climb ends at, the first
        that is no assignment (the last one read when the chain breaks). One read, whatever their number and their depth."""
        rows = self._db.execute(_ABOVE, (json.dumps(list(ids)),)) if ids else ()
        found: dict[int, tuple[str, Owner]] = {}
        for r in rows:  # by depth: the first row says the role above, the last where the climb ends
            role = found[r["root"]][0] if r["root"] in found else r["role"]
            found[r["root"]] = (role, Owner(r["owner_kind"], r["owner_ref"]))
        return found

    def bearing(self, refs: Sequence[str]) -> tuple[set[str], set[int]]:
        """Of `refs`, those an assignment bears as its name, and the ids of the assignments the others are (one short read each)."""
        given = json.dumps(list(refs))
        names = {r[0] for r in self._db.execute("SELECT name FROM assignments WHERE name IN (SELECT value FROM json_each(?))", (given,))}
        numbers = json.dumps([int(r) for r in refs if r.isdigit()])
        ids = {r[0] for r in self._db.execute("SELECT id FROM assignments WHERE id IN (SELECT value FROM json_each(?))", (numbers,))}
        return names, ids

    def listed(
        self,
        *,
        id: int | None = None,
        name: str = "",
        thread: str = "",
        owner: Owner | None = None,
        owners: Sequence[Owner] = (),
        role: str = "",
        archived: bool | None = None,
        limit: int = 0,
        offset: int = 0,
        delegation: bool = False,
        given_by: str = "",
        born_of: Sequence[tuple[str, str]] = (),
    ) -> list[Listed]:
        """`delegation`: only those owned by an assignment; `given_by`: only those owned by an assignment of this role; `born_of`: only
        those born of one of these `(agent, args)`."""
        sql, args = self._where(
            id=id,
            name=name,
            thread=thread,
            owner=owner,
            owners=owners,
            role=role,
            archived=archived,
            delegation=delegation,
            given_by=given_by,
            born_of=born_of,
        )
        page = f"SELECT x.id AS k FROM assignments x{sql}"  # cut on the table alone: the sessions are counted for the rows it keeps
        if limit:
            page += f"{_NEWEST} LIMIT ? OFFSET ?"
            args += [limit, offset]
        return [_load(r) for r in self._db.execute(_LISTED.format(page=page), args)]

    def counted(
        self,
        *,
        owner: Owner | None = None,
        role: str = "",
        thread: str = "",
        archived: bool | None = None,
        delegation: bool = False,
        given_by: str = "",
        born_of: Sequence[tuple[str, str]] = (),
    ) -> int:
        """How many match, exactly, no row loaded; `archived` alone reads the sessions, by the index of their owner."""
        sql, args = self._where(
            owner=owner, role=role, thread=thread, archived=archived, delegation=delegation, given_by=given_by, born_of=born_of
        )
        return int(self._db.execute(f"SELECT COUNT(*) FROM assignments x{sql}", args).fetchone()[0])

    def delegations(self, role: str) -> tuple[dict[str, int], dict[str, int]]:
        """The delegations of an agent counted by partner, over the whole history: `(given, received)`, the agent each was given to and
        the agent each was received from, with how many. Two groupings in SQL, each joining a delegation to the assignment that owns it:
        no session is read and no row loaded."""
        join = "FROM assignments x JOIN assignments o ON x.owner_kind = 'assignment' AND x.owner_ref = CAST(o.id AS TEXT)"
        given = self._db.execute(f"SELECT x.role, COUNT(*) {join} WHERE o.role = ? GROUP BY x.role", (role,))
        received = self._db.execute(f"SELECT o.role, COUNT(*) {join} WHERE x.role = ? GROUP BY o.role", (role,))
        return {r[0]: r[1] for r in given}, {r[0]: r[1] for r in received}

    def by_role(self) -> dict[str, tuple[int, float]]:
        """Every role an assignment has, archived ones included, with how many have it and what their own sessions cost: one grouping in
        SQL, a row a role, no assignment nor session loaded."""
        rows = self._db.execute(f"SELECT x.role, COUNT(*), SUM({_COST}) FROM assignments x GROUP BY x.role")
        return {r[0]: (int(r[1]), float(r[2] or 0)) for r in rows}

    def born(self, role: str) -> list[tuple[str, str]]:
        """The distinct `(agent, args)` an agent's assignments kept at their birth, in the order the first of each was born: what versions
        are numbered from (`model.numbering`), read by SQL grouping with no session and no assignment loaded."""
        rows = self._db.execute(
            "SELECT agent, args FROM assignments WHERE role = ? GROUP BY agent, args ORDER BY MIN(born_at), MIN(id)", (role,)
        )
        return [(r["agent"], r["args"]) for r in rows]

    def lineage(self, role: str) -> list[tuple[str, str, int, str, float]]:
        """What an agent's assignments were born of, one row per distinct `(agent, args)` they kept at their birth, in the order the first of
        each was born: `(agent, args, how many, when the first was born, what their own sessions cost)`. What its versions, its count of
        assignments and their cost are read from: one grouping in SQL, no assignment nor session loaded."""
        rows = self._db.execute(
            f"SELECT x.agent, x.args, COUNT(*) AS n, MIN(x.born_at) AS since, SUM({_COST}) AS cost"
            " FROM assignments x WHERE x.role = ? GROUP BY x.agent, x.args ORDER BY MIN(x.born_at), MIN(x.id)",
            (role,),
        )
        return [(r["agent"], r["args"], int(r["n"]), r["since"], float(r["cost"] or 0)) for r in rows]

    def cursor(self) -> int | None:
        """Where the pass read the runs that ended up to (`Sessions.ended`); None before its first pass."""
        row = self._db.execute("SELECT cursor FROM assignment_ended WHERE id = 1").fetchone()
        return int(row[0]) if row else None

    def save_cursor(self, cursor: int) -> None:
        """Kept only when it moved: a pass with nothing new writes no row, so the ledger's mark stays (ADR 0087)."""
        self._db.execute(
            "INSERT INTO assignment_ended (id, cursor) VALUES (1, ?)"
            " ON CONFLICT(id) DO UPDATE SET cursor = excluded.cursor WHERE cursor != excluded.cursor",
            (cursor,),
        )

    def reach(self, owners: Sequence[tuple[str, Owner]], depth: int) -> tuple[list[Beneath], list[tuple[str, int | None, str]]]:
        """What each owner (`root`, its owner) reaches down to `depth` levels (0 for its own assignments): its assignments, as
        `Beneath`, and the sessions of those assignments and those given to the owner by hand, archived ones too, as `(root, assignment id
        or None, session id)`, both newest first. One climb, one read, whatever the number of owners and levels; no count, no cost."""
        rows = self._climb(owners, depth, assignments=True)
        found = [
            Beneath(root, level, parent, id, name, role, born_at, thread)
            for root, id, sid, level, parent, name, role, thread, born_at, _ in rows
            if sid is None
        ]
        return found, [(r[0], r[1], r[2]) for r in rows if r[2] is not None]

    def below(self, owners: Sequence[tuple[str, Owner]], depth: int) -> list[tuple[str, str]]:
        """The sessions each owner (`root`, its owner) reaches, as `(root, session id)`, newest first: `reach`'s climb, its sessions alone."""
        return [(r[0], r[2]) for r in self._climb(owners, depth, assignments=False)]

    def _climb(self, owners: Sequence[tuple[str, Owner]], depth: int, *, assignments: bool) -> list[sqlite3.Row]:
        """The one climb below the owners, `reach` and `below` read: rows `(root, assignment id, session id, depth, parent, name, role,
        thread, when it was born or started, its order)`, newest first: an assignment reached (no session id, what `assignments` asks), or
        a session."""
        given = json.dumps([[root, o.kind, o.ref] for root, o in owners])
        return self._db.execute(
            f"{_REACH} SELECT d.root, d.id, NULL, d.depth, d.parent, a.name, a.role, a.thread, a.born_at AS at, a.id AS n"
            " FROM d CROSS JOIN assignments a ON a.id = d.id WHERE ?"
            " UNION ALL SELECT d.root, d.id, s.id, NULL, NULL, NULL, NULL, NULL, s.started_at, s.rowid FROM d CROSS JOIN sessions s"
            " ON s.owner_kind = 'assignment' AND s.owner_ref = d.ref"
            " UNION ALL SELECT p.root, NULL, s.id, NULL, NULL, NULL, NULL, NULL, s.started_at, s.rowid FROM p CROSS JOIN sessions s"
            " ON s.owner_kind = p.kind AND s.owner_ref = p.ref"
            " ORDER BY at DESC, n DESC",
            (given, depth - 1, assignments),
        ).fetchall()

    def measured(self, ids: Sequence[int]) -> dict[int, tuple[float, list[tuple[str, str | None]]]]:
        """For each assignment, what its tree cost (its sessions, their sub-sessions, its delegations' at any depth) and its runs, as
        `(started_at, ended_at)`; an assignment without a session is left out. Two recursive queries, whatever their number."""
        tree = json.dumps(list(ids))
        # CROSS JOIN keeps `t` the outer loop, as in `_TREE`: SQLite 3.46 (Linux) otherwise scans `sessions` and indexes `t` on the fly.
        cost = self._db.execute(
            f"{_TREE} SELECT t.root, SUM(s.cost_usd) FROM t CROSS JOIN sessions s ON s.id = t.id GROUP BY t.root", (tree,)
        )
        found: dict[int, tuple[float, list[tuple[str, str | None]]]] = {int(r[0]): (round(float(r[1]), 6), []) for r in cost}
        runs = f"{_TREE} SELECT t.root, r.started_at, r.ended_at FROM t JOIN runs r ON r.session_id = t.id"
        for r in self._db.execute(runs, (tree,)):
            found[int(r[0])][1].append((r[1], r[2]))
        return found

    def given(self, owners: Sequence[Owner]) -> list[tuple[int, str, str]]:
        """The assignments these owners hold, newest first as `listed` orders them, as `(id, role, born_at)` and nothing else: what a
        cost reads of the delegations given, with none of the session counts and names `listed` works out for each."""
        rows = self._db.execute(
            f"SELECT id, role, born_at FROM assignments WHERE (owner_kind, owner_ref) IN {PAIRS} ORDER BY born_at DESC, id DESC",
            (pairs(owners),),
        )
        return [(int(r[0]), r[1], r[2]) for r in rows]

    def session_costs(self, ids: Sequence[int]) -> list[tuple[str, str, float, int, str, bool]]:
        """What the sessions of these assignments cost, archived ones too, newest first as `Sessions.find` orders them: for each, its
        owner (`assignment:<id>`), when it started, its own cost, how many runs it had, its id (what the console's `sessionPath` takes) and whether it runs. One read, by the owner index: the CROSS JOIN
        keeps the list as the outer loop, as `_TREE`, or SQLite scans `sessions` by `owner_kind` alone."""
        rows = self._db.execute(
            "SELECT s.owner_kind || ':' || s.owner_ref, s.started_at, s.cost_usd,"
            " (SELECT COUNT(*) FROM runs r WHERE r.session_id = s.id), s.id, s.status IN ('starting', 'running')"
            " FROM json_each(?) j CROSS JOIN sessions s ON s.owner_kind = 'assignment' AND s.owner_ref = CAST(j.value AS TEXT)"
            " ORDER BY s.started_at DESC, s.rowid DESC",
            (json.dumps(list(ids)),),
        )
        return [(r[0], r[1], float(r[2]), int(r[3]), str(r[4]), bool(r[5])) for r in rows]

    def merge(self, source: str, into: str) -> list[int]:
        """What merging agent `source` into `into` rewrites, in the transaction the caller holds open: the role of the assignments of
        `source` and the threads `about:<source>`; `assignments.agent`, the provenance, stays. Returns the ids moved, oldest first."""
        ids = [r[0] for r in self._db.execute("SELECT id FROM assignments WHERE role = ? ORDER BY id", (source,))]
        self._db.execute("UPDATE assignments SET role = ? WHERE role = ?", (into, source))
        self._db.execute("UPDATE assignments SET thread = ? WHERE thread = ?", (f"about:{into}", f"about:{source}"))
        return ids

    def rethread(self, owner: Owner, was: str, to: str, after: int, rebrief: Callable[[str], str] | None) -> int:
        """The assignments of `owner` born with the thread `was`, of an id above `after`, now hold `to`: how many. In the transaction
        the caller holds open. Their brief is rewritten by `rebrief`, when given."""
        where = "owner_kind = ? AND owner_ref = ? AND thread = ? AND id > ?"
        of = (owner.kind, owner.ref, was, after)
        if rebrief is not None:
            for id, brief in self._db.execute(f"SELECT id, brief FROM assignments WHERE {where}", of).fetchall():
                self._db.execute("UPDATE assignments SET brief = ? WHERE id = ?", (rebrief(brief), id))
        return self._db.execute(f"UPDATE assignments SET thread = ? WHERE {where}", (to, *of)).rowcount

    def roles(self) -> list[str]:
        """The agents some assignment plays, by id."""
        return [r[0] for r in self._db.execute("SELECT DISTINCT role FROM assignments ORDER BY role")]

    def free_name(self, prefix: str) -> str:
        """`<prefix>-<n>`, the first number from 1 that no agent not archived holds."""
        n = 1
        while (held := self.assignment(f"{prefix}-{n}")) is not None and not held.archived:
            n += 1
        return f"{prefix}-{n}"

    @staticmethod
    def _where(
        *,
        id: int | None = None,
        name: str = "",
        thread: str = "",
        owner: Owner | None = None,
        owners: Sequence[Owner] = (),
        role: str = "",
        archived: bool | None = None,
        delegation: bool = False,
        given_by: str = "",
        born_of: Sequence[tuple[str, str]] = (),
    ) -> tuple[str, list[Any]]:
        terms: list[str] = []
        args: list[Any] = []
        if id is not None:
            terms.append("x.id = ?")
            args.append(id)
        if name:
            terms.append("x.name = ?")
            args.append(name)
        if thread:
            terms.append("x.thread = ?")
            args.append(thread)
        if owner is not None:
            terms.append("x.owner_kind = ? AND x.owner_ref = ?")
            args += [owner.kind, owner.ref]
        if owners:
            terms.append(f"(x.owner_kind, x.owner_ref) IN {PAIRS}")  # one parameter: a chain of ORs stops at 1000
            args.append(pairs(owners))
        if role:
            # The `+` keeps an owner's few assignments to the owner's index: SQLite has no statistics, and takes the role's, which holds hundreds
            terms.append("+x.role = ?" if owner is not None else "x.role = ?")
            args.append(role)
        if delegation:
            terms.append("x.owner_kind = 'assignment'")
        if given_by:
            terms.append("x.owner_kind = 'assignment' AND x.owner_ref IN (SELECT CAST(g.id AS TEXT) FROM assignments g WHERE g.role = ?)")
            args.append(given_by)
        if born_of:
            terms.append(f"(x.agent, x.args) IN {PAIRS}")
            args.append(json.dumps([list(pair) for pair in born_of]))
        if archived is not None:
            terms.append(_ARCHIVED if archived else f"NOT {_ARCHIVED}")
        return (" WHERE " + " AND ".join(terms)) if terms else "", args
