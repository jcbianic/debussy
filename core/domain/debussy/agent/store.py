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
from collections.abc import Sequence
from contextlib import AbstractContextManager
from dataclasses import replace
from typing import Any

from debussy.agent.model import AssignmentEntry, Beneath, Listed
from debussy.kernel.caller import Caller, CallerKind, Owner
from debussy.kernel.sqlite import PAIRS, Ledger, pairs

# The brick's part of the ledger's history: each constant is one entry of `debussy.schema.MIGRATIONS`. A change of this table is a new
# constant here and a new entry at the end of that tuple, never an edit of an old one.
#
# 1. The agents, and the adoption of what was there (ADR 0028): each session that something of a brick above owned (neither a session,
# nor the Director, nor `external`) is given an agent born with its name, role, owner, model, effort, folder, title and date, and is then
# owned by it. The one time a brick writes another's table: a line of the ledger's history, never a verb.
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

# 2. An agent's role as a harness's words, as it was declared at its birth (ADR 0032): given to each session it starts.
SCHEMA_V2 = """
    ALTER TABLE agents ADD COLUMN args TEXT NOT NULL DEFAULT '';
"""

# 3. An agent is an assignment (ADR 0042): the table and the kind of its owner take the new word, in the table itself and in the
# sessions it owns. The only place the old word is still written.
SCHEMA_V3 = """
    ALTER TABLE agents RENAME TO assignments;
    DROP INDEX agents_name;
    DROP INDEX agents_owner;
    CREATE INDEX assignments_name ON assignments(name);
    CREATE INDEX assignments_owner ON assignments(owner_kind, owner_ref);
    UPDATE sessions SET owner_kind = 'assignment' WHERE owner_kind = 'agent';
    UPDATE assignments SET owner_kind = 'assignment' WHERE owner_kind = 'agent';
"""

# 4. The agent an assignment was born of, resolved (ADR 0042, D2): its identity whole, as JSON (`identity.Agent.kept`), from which its
# version is read (`model.fingerprint`) and what it was can be read again. An assignment born before has none (''): its version is read
# from its words for Claude Code (`args`).
SCHEMA_V4 = """
    ALTER TABLE assignments ADD COLUMN agent TEXT NOT NULL DEFAULT '';
"""

# 5. The threshold of the post an assignment was born at (ADR 0042, D6), in percent of its sessions' window; 0: its post says none,
# its model's or the instance's holds.
SCHEMA_V5 = """
    ALTER TABLE assignments ADD COLUMN threshold INTEGER NOT NULL DEFAULT 0;
"""

# 6. Whether an assignment is a relief (ADR 0042, D5): its post relieves it at its threshold, rather than it starting a new session.
SCHEMA_V6 = """
    ALTER TABLE assignments ADD COLUMN relief INTEGER NOT NULL DEFAULT 0;
"""

# 7. What a learning proposes (ADR 0042, D8): an agent's file whole, as it would be, and why, for the Director to accept or refuse; and
# the file it was proposed over (`base`, '' when there was none), which an acceptance must still find.
SCHEMA_V7 = """
    CREATE TABLE agent_proposals (
      id INTEGER PRIMARY KEY AUTOINCREMENT, agent TEXT NOT NULL, assignment INTEGER NOT NULL REFERENCES assignments(id),
      proposed_at TEXT NOT NULL, file TEXT NOT NULL, why TEXT NOT NULL, base TEXT NOT NULL DEFAULT '',
      decision TEXT NOT NULL DEFAULT '' CHECK (decision IN ('', 'accepted', 'refused')), decided_at TEXT NOT NULL DEFAULT '');
    CREATE INDEX agent_proposals_agent ON agent_proposals(agent);
"""

# 8. Where the pass read the runs that ended up to (`Sessions.ended`): the cursor it keeps, one row, none before its first pass.
SCHEMA_V8 = """
    CREATE TABLE assignment_ended (id INTEGER PRIMARY KEY CHECK (id = 1), cursor INTEGER NOT NULL);
"""

# 9. The thread an assignment was born with (ADR 0076, H6): what its owner gave it to hold (`steward`, `stage:<state>`, `task:<n>`,
# `talk`, `about:<agent>`), opaque to the brick but for its own words. A name `<word>-<owner's ref>…` is read only of an owner that is
# neither the Director nor an assignment: the brick names no other. An assignment born before has the one its name said: the last
# time a name is read, frozen here. A name that says none (a subject, an handler) leaves '' .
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

# 10. Whether an assignment is read-only (ADR 0079): the mark of its birth, kept, so that each launch (which works its arguments and the
# tools it expects out from the agent it keeps) goes on without the tools that write; 0 for every assignment born before.
SCHEMA_V10 = """
    ALTER TABLE assignments ADD COLUMN read_only INTEGER NOT NULL DEFAULT 0;
"""

# 11. What an assignment was given to run on at its birth (`Kit`, ADR 0090), as JSON, in no harness's words: it takes the place of `args`,
# which stay read for the assignments of before and are no longer written.
SCHEMA_V11 = """
    ALTER TABLE assignments ADD COLUMN kit TEXT NOT NULL DEFAULT '';
"""

# 12. How a conversation was closed (ADR 0092): '' (not closed), `done` or `dropped`, kept on the assignment, read only while it is archived.
SCHEMA_V12 = """
    ALTER TABLE assignments ADD COLUMN outcome TEXT NOT NULL DEFAULT '';
"""

# 13. A learning's proposal has no table any more: what an agent learns lands in its file through a pull request (ADR 0042, D8, amended).
# Earlier migrations that cite the table apply before this one.
SCHEMA_V13 = "DROP TABLE agent_proposals;"

# 14. An agent's assignments found by its role: the delegations it gave and received are counted by partner, which scanned the table.
SCHEMA_V14 = "CREATE INDEX assignments_role ON assignments(role);"

# 15. The runner an agent is born at, kept for its sessions and for its delegations: `''` the Hub's (ADR 0106).
SCHEMA_V15 = "ALTER TABLE assignments ADD COLUMN runner TEXT NOT NULL DEFAULT '';"

# An agent's sessions, counted and summed, and what an agent owner is called. The owner is found by its primary key (`CAST(.. AS INTEGER)`
# reads a numeric prefix, so the text equality keeps only the canonical references).
_OWN = "s.owner_kind = 'assignment' AND s.owner_ref = CAST(a.id AS TEXT)"


def _listed(source: str) -> str:
    """The query that reads an assignment with its sessions counted and summed and the name of its owner, over `source`: the table, or
    a page of it already cut (`Store.listed`), so that the sessions are counted for the rows kept and not for all."""
    return f"""
    SELECT a.*,
      (SELECT COUNT(*) FROM sessions s WHERE {_OWN}) AS n_sessions,
      (SELECT COUNT(*) FROM sessions s WHERE {_OWN} AND s.archived_at IS NULL) AS n_live,
      (SELECT COALESCE(SUM(s.cost_usd), 0) FROM sessions s WHERE {_OWN}) AS cost,
      COALESCE(o.name, '') AS owner_name
    FROM {source} a
    LEFT JOIN assignments o ON a.owner_kind = 'assignment' AND o.id = CAST(a.owner_ref AS INTEGER)
      AND CAST(o.id AS TEXT) = a.owner_ref"""


_LISTED = _listed("assignments")

_ARCHIVED = "(x.n_sessions > 0 AND x.n_live = 0)"
# The tree of each assignment given (a JSON list of ids): its delegations at any depth (`d`), then their sessions and every sub-session
# below them (`t`), each row keeping the assignment it was reached from (`root`). `d` is MATERIALIZED and carries its reference already as
# text (`ref`), and each recursive step puts the table on the left of a CROSS JOIN: SQLite then computes `d` once and reads
# `assignments` and `sessions` through `(owner_kind, owner_ref)`, instead of re-evaluating `d` for every row it scans.
_TREE = """
    WITH RECURSIVE
      d(root, id, ref, depth) AS MATERIALIZED (SELECT value, value, CAST(value AS TEXT), 0 FROM json_each(?)
        UNION SELECT d.root, c.id, CAST(c.id AS TEXT), d.depth + 1 FROM d CROSS JOIN assignments c
          ON c.owner_kind = 'assignment' AND c.owner_ref = d.ref
        WHERE d.depth < 64),
      t(root, id, depth) AS (SELECT d.root, s.id, 0 FROM d CROSS JOIN sessions s ON s.owner_kind = 'assignment' AND s.owner_ref = d.ref
        UNION SELECT t.root, s.id, t.depth + 1 FROM t CROSS JOIN sessions s ON s.owner_kind = 'session' AND s.owner_ref = t.id WHERE t.depth < 64)"""


# What an owner reaches (`reach`): its assignments (`d`, depth 0) and the delegations below them, down to a depth given, each row keeping
# the owner it was reached from (`root`, as the caller wrote it) and its parent; `d` is materialized and each step reads through the
# owner indexes, as `_TREE`. `p`: the owners, a JSON list of [root, kind, ref].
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

    def entries(self, ids: Sequence[int]) -> dict[int, AssignmentEntry]:
        """The entries of these assignment ids in one read of `assignments` alone (no session counted): what a label needs. One JSON
        parameter, so no limit of 999 variables."""
        if not ids:
            return {}
        rows = self._db.execute("SELECT * FROM assignments WHERE id IN (SELECT value FROM json_each(?))", (json.dumps(list(ids)),))
        return {int(e.id): e for e in map(_entry, rows) if e.id is not None}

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
        if limit and archived is None:  # nothing computed is asked: cut the page on the table, then count the sessions of its rows
            page = f"(SELECT * FROM assignments x{sql} ORDER BY x.born_at DESC, x.id DESC LIMIT ? OFFSET ?)"
            sql, args = f"SELECT * FROM ({_listed(page)}) x ORDER BY x.born_at DESC, x.id DESC", [*args, limit, offset]
        else:
            sql = f"SELECT * FROM ({_LISTED}) x{sql} ORDER BY x.born_at DESC, x.id DESC"
            if limit:
                sql += " LIMIT ? OFFSET ?"
                args += [limit, offset]
        return [_load(r) for r in self._db.execute(sql, args)]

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
        """How many match, exactly. Without `archived` (which reads the sessions) only the table is read, no row loaded."""
        sql, args = self._where(
            owner=owner, role=role, thread=thread, archived=archived, delegation=delegation, given_by=given_by, born_of=born_of
        )
        source = "assignments" if archived is None else f"({_LISTED})"
        return int(self._db.execute(f"SELECT COUNT(*) FROM {source} x{sql}", args).fetchone()[0])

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
        rows = self._db.execute(
            f"SELECT a.role, COUNT(*), SUM((SELECT COALESCE(SUM(s.cost_usd), 0) FROM sessions s WHERE {_OWN})) FROM assignments a GROUP BY a.role"
        )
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
            "SELECT a.agent, a.args, COUNT(*) AS n, MIN(a.born_at) AS since,"
            f" SUM((SELECT COALESCE(SUM(s.cost_usd), 0) FROM sessions s WHERE {_OWN})) AS cost"
            " FROM assignments a WHERE a.role = ? GROUP BY a.agent, a.args ORDER BY MIN(a.born_at), MIN(a.id)",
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
        `Beneath`, and the sessions of those assignments and those given to the owner by hand, archived ones too, newest first, as
        `(root, assignment id or None, session id)`. One climb, one read, whatever the number of owners and levels; no count, no cost."""
        rows = self._climb(owners, depth, assignments=True)
        return [Beneath(r[1], r[3], r[4], r[2], r[5], r[6], r[7], r[8]) for r in rows if r[0] == "a"], [
            (r[1], r[2], r[9]) for r in rows if r[0] == "s"
        ]

    def below(self, owners: Sequence[tuple[str, Owner]], depth: int) -> list[tuple[str, str]]:
        """The sessions each owner (`root`, its owner) reaches, as `(root, session id)`, newest first: `reach`'s climb, its sessions alone."""
        return [(r[1], r[9]) for r in self._climb(owners, depth, assignments=False)]

    def _climb(self, owners: Sequence[tuple[str, Owner]], depth: int, *, assignments: bool) -> list[sqlite3.Row]:
        """The one climb below the owners, `reach` and `below` read: rows `(kind, root, assignment id, depth, parent, name, role, born_at,
        thread, session id, started_at, rowid)`, `a` for an assignment reached (what `assignments` asks), `s` for a session, newest first."""
        given = json.dumps([[root, o.kind, o.ref] for root, o in owners])
        return self._db.execute(
            f"{_REACH} SELECT 'a' AS k, d.root, d.id, d.depth, d.parent, a.name, a.role, a.born_at, a.thread, NULL, NULL AS at, NULL AS n"
            " FROM d JOIN assignments a ON a.id = d.id WHERE ?"
            " UNION ALL SELECT 's', d.root, d.id, NULL, NULL, NULL, NULL, NULL, NULL, s.id, s.started_at, s.rowid FROM d CROSS JOIN sessions s"
            " ON s.owner_kind = 'assignment' AND s.owner_ref = d.ref"
            " UNION ALL SELECT 's', p.root, NULL, NULL, NULL, NULL, NULL, NULL, NULL, s.id, s.started_at, s.rowid FROM p CROSS JOIN sessions s"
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

    def session_costs(self, ids: Sequence[int]) -> list[tuple[str, str, float, int, str]]:
        """What the sessions of these assignments cost, archived ones too, newest first as `Sessions.find` orders them: for each, its
        owner (`assignment:<id>`), when it started, its own cost, how many runs it had and its id (what the console's `sessionPath` takes). One read, by the owner index: the CROSS JOIN
        keeps the list as the outer loop, as `_TREE`, or SQLite scans `sessions` by `owner_kind` alone."""
        rows = self._db.execute(
            "SELECT s.owner_kind || ':' || s.owner_ref, s.started_at, s.cost_usd,"
            " (SELECT COUNT(*) FROM runs r WHERE r.session_id = s.id), s.id"
            " FROM json_each(?) j CROSS JOIN sessions s ON s.owner_kind = 'assignment' AND s.owner_ref = CAST(j.value AS TEXT)"
            " ORDER BY s.started_at DESC, s.rowid DESC",
            (json.dumps(list(ids)),),
        )
        return [(r[0], r[1], float(r[2]), int(r[3]), str(r[4])) for r in rows]

    def merge(self, source: str, into: str) -> list[int]:
        """What merging agent `source` into `into` rewrites, in the transaction the caller holds open: the role of the assignments of
        `source` and the threads `about:<source>`; `assignments.agent`, the provenance, stays. Returns the ids moved, oldest first."""
        ids = [r[0] for r in self._db.execute("SELECT id FROM assignments WHERE role = ? ORDER BY id", (source,))]
        self._db.execute("UPDATE assignments SET role = ? WHERE role = ?", (into, source))
        self._db.execute("UPDATE assignments SET thread = ? WHERE thread = ?", (f"about:{into}", f"about:{source}"))
        return ids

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
            terms.append("x.role = ?")
            args.append(role)
        if delegation:
            terms.append("x.owner_kind = 'assignment'")
        if given_by:
            terms.append("x.owner_kind = 'assignment' AND x.owner_ref IN (SELECT CAST(g.id AS TEXT) FROM assignments g WHERE g.role = ?)")
            args.append(given_by)
        if born_of:
            terms.append(
                f"(x.agent, x.args) IN {PAIRS}"
            )  # the `(agent, args)` a version is made of (one version may have several spellings)
            args.append(json.dumps([list(pair) for pair in born_of]))
        if archived is not None:
            terms.append(_ARCHIVED if archived else f"NOT {_ARCHIVED}")
        return (" WHERE " + " AND ".join(terms)) if terms else "", args
