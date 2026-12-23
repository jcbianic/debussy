"""store: the module Journal's table in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`), lines in and out as
`Entry`. It writes only its own table, `journal` (and the marker `journal_purged`), and only inserts into it: no line is updated, and none
is deleted but with its whole owner's (`purge`), which two triggers hold in the ledger itself (ADR 0062). It opens no transaction: a line is written in its owner's.

    store.write(entry)                          # placed: the entry with its place
    store.of_each(["ticket:12", …], kinds)      # each owner's lines, in order (of these kinds)
    store.last(["ticket:12", …], kinds)         # each owner's last line of these kinds
    store.before(["ticket:12", …], until)      # each owner's last line before a stamp
    store.lines(owners=…, owner_kinds=, kinds=, state=, actor=, before=, after=, since=, until=, limit=)   # the lines at a scope in a window, and whether more remain"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Iterator
from dataclasses import replace
from typing import Any

from debussy.journal.model import Entry
from debussy.kernel.caller import Caller, is_director, pair
from debussy.kernel.sqlite import Ledger

# One entry of `schema.MIGRATIONS` each, never edited once shipped. A line's place is its `id`, one sequence for every owner (AUTOINCREMENT: a place is never given twice); a line is never rewritten nor removed, and the ledger refuses it.
SCHEMA_V1 = """
    CREATE TABLE journal (
      id INTEGER PRIMARY KEY AUTOINCREMENT, owner_kind TEXT NOT NULL, owner_ref TEXT NOT NULL, at TEXT NOT NULL,
      actor_kind TEXT NOT NULL CHECK (actor_kind IN ('director', 'session', 'engine')), actor_ref TEXT NOT NULL DEFAULT '',
      kind TEXT NOT NULL, text TEXT NOT NULL DEFAULT '', data TEXT NOT NULL DEFAULT '{}', state TEXT NOT NULL DEFAULT '');
    CREATE INDEX journal_owner ON journal(owner_kind, owner_ref, id);
    CREATE INDEX journal_state ON journal(state, id);
    CREATE TRIGGER journal_never_rewritten BEFORE UPDATE ON journal
      BEGIN SELECT RAISE(ABORT, 'a line of a journal is never rewritten'); END;
    CREATE TRIGGER journal_never_removed BEFORE DELETE ON journal
      BEGIN SELECT RAISE(ABORT, 'a line of a journal is never removed'); END;
"""

# A journal goes with the owner that held it when the owner is deleted: the only removal, announced by a row of `journal_purged` that the same transaction takes back, so the table is empty outside a purge. The trigger refuses every other deletion.
SCHEMA_V2 = """
    CREATE TABLE journal_purged (owner_kind TEXT NOT NULL, owner_ref TEXT NOT NULL, PRIMARY KEY (owner_kind, owner_ref));
    DROP TRIGGER journal_never_removed;
    CREATE TRIGGER journal_never_removed BEFORE DELETE ON journal
      WHEN NOT EXISTS (SELECT 1 FROM journal_purged WHERE owner_kind = OLD.owner_kind AND owner_ref = OLD.owner_ref)
      BEGIN SELECT RAISE(ABORT, 'a line of a journal is never removed'); END;
"""

SCHEMA_V3 = "CREATE INDEX journal_kind ON journal(kind, id);"

_READ = "SELECT owner_kind, owner_ref, at, actor_kind, actor_ref, kind, text, id, data, state FROM journal"
_decoded = json.JSONDecoder().raw_decode  # `json.loads` without its care for what stands around: `write` put nothing there


def _owned(owners: Iterable[str]) -> tuple[str, list[Any]]:
    """The lines of these owners, as a term of a query and its arguments: by kind, then the refs of that kind (its index's order)."""
    refs: dict[str, set[str]] = {}
    for o in owners:
        kind, ref = pair(o)
        refs.setdefault(kind, set()).add(ref)
    if not refs:
        return "0", []  # none named is none, not all
    term = " OR ".join("(owner_kind = ? AND owner_ref IN (SELECT value FROM json_each(?)))" for _ in refs)
    return f"({term})", [x for kind, r in sorted(refs.items()) for x in (kind, json.dumps(sorted(r)))]


def _kinds(kinds: Iterable[str] | None) -> tuple[str, list[Any]]:
    return ("", []) if kinds is None else (" AND kind IN (SELECT value FROM json_each(?))", [json.dumps(sorted(set(kinds)))])


class JournalStore:
    def __init__(self, ledger: Ledger):
        self._ledger = ledger

    @property
    def _db(self) -> sqlite3.Connection:
        return self._ledger.db

    def write(self, e: Entry) -> Entry:
        cur = self._db.execute(
            "INSERT INTO journal (owner_kind, owner_ref, at, actor_kind, actor_ref, kind, text, data, state)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (*pair(e.owner), e.at, e.actor.kind, e.actor.ref, e.kind, e.text, json.dumps(e.data, ensure_ascii=False), e.state),
        )
        return replace(e, id=int(cur.lastrowid or 0))

    def purge(self, owners: Iterable[str]) -> int:
        """Every line of these owners removed (how many): announced to the trigger by a row each, taken back at once."""
        gone = 0
        for o in owners:
            kind, ref = pair(o)
            self._db.execute("INSERT OR IGNORE INTO journal_purged (owner_kind, owner_ref) VALUES (?, ?)", (kind, ref))
            gone += self._db.execute("DELETE FROM journal WHERE owner_kind = ? AND owner_ref = ?", (kind, ref)).rowcount
            self._db.execute("DELETE FROM journal_purged WHERE owner_kind = ? AND owner_ref = ?", (kind, ref))
        return gone

    def of_each(self, owners: Iterable[str], kinds: Iterable[str] | None = None, actor: Caller | None = None) -> dict[str, list[Entry]]:
        owners = list(owners)
        found: dict[str, list[Entry]] = {o: [] for o in owners}
        (owned, args), (kind, more) = _owned(owners), _kinds(kinds)
        by, who = _by(actor)
        for e in _entries(self._db.execute(f"{_READ} WHERE {owned}{kind}{by} ORDER BY id", [*args, *more, *who])):
            found[e.owner].append(e)
        return found

    def last(self, owners: Iterable[str], kinds: Iterable[str] | None) -> dict[str, Entry]:
        (owned, args), (kind, more) = _owned(owners), _kinds(kinds)
        sql = f"{_READ} WHERE id IN (SELECT MAX(id) FROM journal WHERE {owned}{kind} GROUP BY owner_kind, owner_ref)"
        return {e.owner: e for e in _entries(self._db.execute(sql, [*args, *more]))}

    def before(self, owners: Iterable[str], until: str) -> dict[str, Entry]:
        """Each of these owners' last line stamped before `until` (an owner that has none is left out)."""
        owned, args = _owned(owners)
        sql = f"{_READ} WHERE id IN (SELECT MAX(id) FROM journal WHERE {owned} AND at<? GROUP BY owner_kind, owner_ref)"
        return {e.owner: e for e in _entries(self._db.execute(sql, [*args, until]))}

    def lines(
        self,
        *,
        owners: Iterable[str] | None,
        owner_kinds: Iterable[str],
        kinds: Iterable[str],
        state: str,
        actor: Caller | None,
        before: int,
        after: int,
        since: str,
        until: str,
        limit: int,
    ) -> tuple[list[Entry], bool]:
        """The lines in scope, in their order: the last `limit` of them (those after `after`: the first `limit`), and whether more remain
        in that window. The scope is the owners named and every owner of `owner_kinds` (neither: any owner), the lines of `kinds` (none: of
        any kind), the state, the actor; the
        window, the places `before` and `after`, and the stamps from `since` (included) to `until` (excluded)."""
        terms: list[str] = []
        args: list[Any] = []
        wholly = sorted(set(owner_kinds))
        if owners is not None or wholly:
            owned, more = _owned(owners if owners is not None else [])
            whole = "owner_kind IN (SELECT value FROM json_each(?))"
            if wholly and owners is not None:
                terms.append(f"({owned} OR {whole})")
                args += [*more, json.dumps(wholly)]
            elif wholly:
                terms.append(whole)
                args.append(json.dumps(wholly))
            else:
                terms.append(owned)
                args += more
        if kinds := sorted(set(kinds)):
            terms.append("kind IN (SELECT value FROM json_each(?))")
            args.append(json.dumps(kinds))
        if state:
            terms.append("state=?")
            args.append(state)
        if actor is not None:
            term, more = _by(actor)
            terms.append(term.removeprefix(" AND "))
            args += more
        for term, value in (("id<?", before), ("id>?", after), ("at>=?", since), ("at<?", until)):
            if value:
                terms.append(term)
                args.append(value)
        where = (" WHERE " + " AND ".join(terms)) if terms else ""
        # Left to itself, the planner reads a scope's owners by `journal_owner` and filters every line they have by kind: an owner's
        # lines are many, those of one kind few.
        index = " INDEXED BY journal_kind" if kinds else ""
        rows = self._db.execute(f"{_READ}{index}{where} ORDER BY id {'ASC' if after else 'DESC'} LIMIT ?", [*args, limit + 1]).fetchall()
        kept = rows[:limit] if after else rows[:limit][::-1]
        return [*_entries(kept)], len(rows) > limit


def _by(actor: Caller | None) -> tuple[str, list[str]]:
    """The term that keeps an actor's lines: a Director with no login is every Director, signed or not; the others by kind and ref."""
    if actor is None:
        return "", []
    if is_director(actor) and not actor.ref:
        return " AND actor_kind = ?", ["director"]
    return " AND actor_kind = ? AND actor_ref = ?", [actor.kind, actor.ref]


def _entries(rows: Iterable[sqlite3.Row]) -> Iterator[Entry]:
    """These rows, as `_READ` reads them, one by one. A page reads thousands of lines, written by a few and most with no data: an actor is
    made once, and no JSON is decoded for nothing."""
    actors: dict[tuple[str, str], Caller] = {}
    for owner_kind, owner_ref, at, by, who, kind, text, id, data, state in rows:
        if (actor := actors.get((by, who))) is None:
            actor = actors[by, who] = Caller(by, who)
        yield Entry(f"{owner_kind}:{owner_ref}", at, actor, kind, text, id, {} if data == "{}" else _decoded(data)[0], state)
