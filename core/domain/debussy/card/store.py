"""store: the Card brick's tables in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`), rows in and out as the
brick's dataclasses. It writes only its own tables: `cards` and `card_journal` (the append-only journal of each card, each line with its
data in JSON, an artifact's type and file, a decision's option and note, and the state the card was at). The file's
machinery (WAL, migrations, transactions, `:memory:` for a test) is the kernel's `Ledger`.

    store.card(12)                         # by its number, or None
    store.listed(board="self", query="x")  # newest first, a page of them
    store.lines(board="self", limit=100)   # the last lines of its cards' journals, in order, and whether older ones remain"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Sequence
from contextlib import AbstractContextManager
from dataclasses import replace
from typing import Any

from debussy.card.model import CardEntry, Entry
from debussy.kernel.caller import Caller
from debussy.kernel.sqlite import Ledger

# The brick's part of the ledger's history: each constant is one entry of `debussy.schema.MIGRATIONS`. A change of these tables is a
# new constant here and a new entry at the end of that tuple, never an edit of an old one. A card's journal goes with the card.
SCHEMA_V1 = """
    CREATE TABLE cards (
      id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, brief TEXT NOT NULL DEFAULT '',
      board TEXT NOT NULL DEFAULT '', state TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
      requester_kind TEXT NOT NULL CHECK (requester_kind IN ('director', 'session', 'engine')),
      requester_ref TEXT NOT NULL DEFAULT '');
    CREATE INDEX cards_board ON cards(board, state);
    CREATE TABLE card_journal (
      id INTEGER PRIMARY KEY AUTOINCREMENT, card_id INTEGER NOT NULL REFERENCES cards(id) ON DELETE CASCADE, at TEXT NOT NULL,
      actor_kind TEXT NOT NULL CHECK (actor_kind IN ('director', 'session', 'engine')), actor_ref TEXT NOT NULL DEFAULT '',
      kind TEXT NOT NULL, text TEXT NOT NULL DEFAULT '');
    CREATE INDEX card_journal_card ON card_journal(card_id, id);
"""

# A card is archived, never deleted: set, `archived_at` takes it out of the default lists and off its board.
SCHEMA_V2 = """
    ALTER TABLE cards ADD COLUMN archived_at TEXT;
"""

# A deposit and a decision are lines of the journal, with their data (ADR 0021): no table beside the journal to keep in step with it.
SCHEMA_V3 = """
    ALTER TABLE card_journal ADD COLUMN data TEXT NOT NULL DEFAULT '{}';
"""

# A card's type on its board, fixed at creation (ADR 0022); empty for a card of before, which takes its board's first.
SCHEMA_V4 = """
    ALTER TABLE cards ADD COLUMN type TEXT NOT NULL DEFAULT '';
"""

# When a card entered its state (ADR 0023): `updated_at` moves with archiving too. Filled from the journal's last `state` line.
SCHEMA_V5 = """
    ALTER TABLE cards ADD COLUMN state_at TEXT NOT NULL DEFAULT '';
    UPDATE cards SET state_at = COALESCE(
      (SELECT at FROM card_journal j WHERE j.card_id = cards.id AND j.kind = 'state' ORDER BY j.id DESC LIMIT 1), '');
"""

# Each line keeps the state the card was at once it was written (the one a `state` line enters), so a journal is read at any scope,
# a state's among them; the lines already written get the state of the last `state` line up to them.
SCHEMA_V6 = """
    ALTER TABLE card_journal ADD COLUMN state TEXT NOT NULL DEFAULT '';
    UPDATE card_journal SET state = COALESCE((
      SELECT s.text FROM card_journal AS s
      WHERE s.card_id = card_journal.card_id AND s.kind = 'state' AND s.id <= card_journal.id ORDER BY s.id DESC LIMIT 1), '');
    CREATE INDEX card_journal_state ON card_journal(state, id);
"""

# The issue a card was armed from (`owner/name#12`), fixed at creation; empty for any other. What finds the card an issue armed.
SCHEMA_V7 = """
    ALTER TABLE cards ADD COLUMN issue TEXT NOT NULL DEFAULT '';
    CREATE INDEX cards_issue ON cards(issue) WHERE issue != '';
"""

# A card told it waits in line at a state (its board's capacity for that state), for the state entry it was told at (`state_at`): the
# row stays until it is told its turn, so each is told once.
SCHEMA_V8 = """
    CREATE TABLE card_in_line (
      card_id INTEGER PRIMARY KEY REFERENCES cards(id) ON DELETE CASCADE, state TEXT NOT NULL, state_at TEXT NOT NULL);
"""

# A card told to the stage master of the state it entered, for the entry it was told at (`state_at`): one row per card, each entry told once.
SCHEMA_V9 = """
    CREATE TABLE card_stage_told (
      card_id INTEGER PRIMARY KEY REFERENCES cards(id) ON DELETE CASCADE, state TEXT NOT NULL, state_at TEXT NOT NULL);
"""

# The routine of its board a card was opened by (ADR 0041), fixed at creation; and the routines switched off on this machine, since when:
# a routine with no row is on. What a routine last did is read from its cards, not kept beside them.
SCHEMA_V10 = """
    ALTER TABLE cards ADD COLUMN routine TEXT NOT NULL DEFAULT '';
    CREATE INDEX cards_routine ON cards(board, routine) WHERE routine != '';
    CREATE TABLE card_routine_off (board TEXT NOT NULL, routine TEXT NOT NULL, since TEXT NOT NULL, PRIMARY KEY (board, routine));
"""

# The task master that keeps a card stalled once (ADR 0046): the agent's name, until the card ends, which frees its place in the pool; and
# the stop it was last told of, the stamp its activity says it since: one row per card, replaced by the stop that follows.
SCHEMA_V11 = """
    CREATE TABLE card_watch (card_id INTEGER PRIMARY KEY REFERENCES cards(id) ON DELETE CASCADE, watcher TEXT NOT NULL);
    CREATE TABLE card_watch_told (card_id INTEGER PRIMARY KEY REFERENCES cards(id) ON DELETE CASCADE, since TEXT NOT NULL);
"""

# A card put aside by the Director (ADR 0059): since when, why, and what was said to its orchestrator meanwhile (a JSON list of texts, told
# in one message when it resumes). A row is a card in pause; resuming deletes it.
SCHEMA_V12 = """
    CREATE TABLE card_pause (
      card_id INTEGER PRIMARY KEY REFERENCES cards(id) ON DELETE CASCADE, since TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '',
      held TEXT NOT NULL DEFAULT '[]');
"""

# The deposits already written, handed to the module Artefact's table (ADR 0060, D9): one row per `artifact` line, owned by its card
# (`card`, its number), at the line's place; the pruned ones marked with the place of the `pruned` line that named them. The lines keep
# their data, frozen: a line of the journal is never rewritten.
SCHEMA_V13 = """
    INSERT INTO artifacts (owner_kind, owner_ref, place, at, actor_kind, actor_ref, type, name, file, url, token, interactive, content,
      commit_sha, commit_at)
    SELECT 'card', CAST(card_id AS TEXT), id, at, actor_kind, actor_ref, COALESCE(json_extract(data, '$.type'), ''), text,
      COALESCE(json_extract(data, '$.file'), ''), COALESCE(json_extract(data, '$.url'), ''), COALESCE(json_extract(data, '$.set'), ''),
      json_extract(data, '$.interactive') IS NOT NULL,
      json_patch(json_patch(
        CASE WHEN json_extract(data, '$.questions') IS NULL THEN '{}'
          ELSE json_object('questions', json(json_extract(data, '$.questions'))) END,
        CASE WHEN json_extract(data, '$.plan') IS NULL THEN '{}' ELSE json_object('plan', json(json_extract(data, '$.plan'))) END),
        CASE WHEN json_extract(data, '$.key') IS NULL THEN '{}' ELSE json_object('shot', json_object(
          'key', json_extract(data, '$.key'), 'description', COALESCE(json_extract(data, '$.description'), ''),
          'side', json_extract(data, '$.side'), 'config', COALESCE(json_extract(data, '$.config'), ''),
          'expect', COALESCE(json_extract(data, '$.expect'), ''), 'ref', COALESCE(json_extract(data, '$.ref'), ''))) END),
      COALESCE(json_extract(data, '$.commit'), ''), COALESCE(json_extract(data, '$.commit_at'), '')
    FROM card_journal WHERE kind = 'artifact';
    UPDATE artifacts SET pruned = COALESCE((
      SELECT MAX(p.id) FROM card_journal AS p, json_each('[' || COALESCE(json_extract(p.data, '$.lines'), '') || ']') AS x
      WHERE p.kind = 'pruned' AND CAST(p.card_id AS TEXT) = artifacts.owner_ref AND x.value = artifacts.place), 0)
    WHERE owner_kind = 'card';
"""

# What a search looks into: the title and the brief.
_SEARCHED = ("title", "brief")


def _where(
    board: str, state: str, query: str, archived: bool | None, outside: Sequence[str] = (), ids: Iterable[int] | None = None
) -> tuple[str, list[Any]]:
    terms: list[str] = []
    args: list[Any] = []
    if ids is not None:  # none named is none, not all
        terms.append("id IN (SELECT value FROM json_each(?))")
        args.append(json.dumps(sorted(set(ids))))
    if archived is not None:
        terms.append("archived_at IS NOT NULL" if archived else "archived_at IS NULL")
    for column, value in (("board", board), ("state", state)):
        if value:
            terms.append(f"{column}=?")
            args.append(value)
    if outside:
        terms.append(f"state NOT IN ({', '.join('?' * len(outside))})")
        args += outside
    if query:
        matches = [f"instr(lower({c}), lower(?)) > 0" for c in _SEARCHED]
        args += [query] * len(_SEARCHED)
        number = query.removeprefix("#")
        if number.isascii() and number.isdigit():  # a card is also found by its number, `31` or `#31`
            matches.append("id=?")
            args.append(int(number))
        terms.append("(" + " OR ".join(matches) + ")")
    return (" WHERE " + " AND ".join(terms)) if terms else "", args


class CardStore:
    def __init__(self, ledger: Ledger):
        self._ledger = ledger
        self._db = ledger.db

    def transaction(self) -> AbstractContextManager[None]:
        """One write transaction on the ledger (BEGIN IMMEDIATE): what is read inside is not changed by another process before the
        commit, and everything written is kept whole, or not at all."""
        return self._ledger.transaction()

    def card(self, id: int) -> CardEntry | None:
        r = self._db.execute("SELECT * FROM cards WHERE id=?", (id,)).fetchone()
        return _card(r) if r else None

    def add_card(self, c: CardEntry) -> CardEntry:
        cur = self._db.execute(
            "INSERT INTO cards (title, brief, board, state, state_at, created_at, updated_at, requester_kind, requester_ref, type, issue, routine)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                c.title,
                c.brief,
                c.board,
                c.state,
                c.state_at,
                c.created_at,
                c.updated_at,
                c.requester.kind,
                c.requester.ref,
                c.type,
                c.issue,
                c.routine,
            ),
        )
        return replace(c, id=int(cur.lastrowid or 0))

    def set_state(self, id: int, state: str, at: str) -> None:
        self._db.execute("UPDATE cards SET state=?, state_at=?, updated_at=? WHERE id=?", (state, at, at, id))

    def set_type(self, id: int, type: str, at: str) -> None:
        self._db.execute("UPDATE cards SET type=?, updated_at=? WHERE id=?", (type, at, id))

    def set_title(self, id: int, title: str, at: str) -> None:
        self._db.execute("UPDATE cards SET title=?, updated_at=? WHERE id=?", (title, at, id))

    def archive(self, id: int, archived_at: str | None, at: str) -> None:
        """The card archived at `archived_at`, or no longer archived (None)."""
        self._db.execute("UPDATE cards SET archived_at=?, updated_at=? WHERE id=?", (archived_at, at, id))

    def listed(
        self,
        *,
        board: str = "",
        state: str = "",
        query: str = "",
        archived: bool | None = False,
        outside: Sequence[str] = (),
        ids: Iterable[int] | None = None,
        limit: int = 0,
        offset: int = 0,
    ) -> list[CardEntry]:
        """The cards, newest first; `archived` False (the default) or True keeps only the cards not archived or the archived ones, None
        all of them; `outside`, the states to leave out; `ids`, only these numbers (None: any)."""
        where, args = _where(board, state, query, archived, outside, ids)
        page = " LIMIT ? OFFSET ?" if limit or offset else ""
        args += [limit or -1, offset] if page else []
        return [_card(r) for r in self._db.execute(f"SELECT * FROM cards{where} ORDER BY id DESC{page}", args)]

    def boards(self) -> list[str]:
        """The boards that have cards not archived, by id."""
        sql = "SELECT DISTINCT board FROM cards WHERE board<>'' AND archived_at IS NULL ORDER BY board"
        return [str(r[0]) for r in self._db.execute(sql)]

    def counts(self) -> list[tuple[str, str, int]]:
        """How many cards not archived each board has at each state, as (board, state, count)."""
        sql = "SELECT board, state, COUNT(*) FROM cards WHERE board<>'' AND archived_at IS NULL GROUP BY board, state ORDER BY board, state"
        return [(str(r[0]), str(r[1]), int(r[2])) for r in self._db.execute(sql)]

    def counted(
        self, *, board: str = "", state: str = "", query: str = "", archived: bool | None = False, ids: Iterable[int] | None = None
    ) -> int:
        where, args = _where(board, state, query, archived, ids=ids)
        return int(self._db.execute(f"SELECT COUNT(*) FROM cards{where}", args).fetchone()[0])

    def open_count(self, board: str, ended: Sequence[str]) -> int:
        """The cards of the board not archived, but those at one of these states."""
        marks = ",".join("?" * len(ended))
        sql = f"SELECT COUNT(*) FROM cards WHERE board=? AND archived_at IS NULL AND state NOT IN ({marks})"
        return int(self._db.execute(sql, (board, *ended)).fetchone()[0])

    def armed(self, issues: Iterable[str]) -> dict[str, int]:
        """The cards not archived armed from these issues: an issue's reference -> its card (the first, if ever there were two)."""
        refs = list(issues)
        found: dict[str, int] = {}
        if refs:
            marks = ",".join("?" * len(refs))
            sql = f"SELECT issue, id FROM cards WHERE archived_at IS NULL AND issue IN ({marks}) ORDER BY id"
            for r in self._db.execute(sql, refs):
                found.setdefault(r["issue"], r["id"])
        return found

    def last_routines(self, board: str) -> dict[str, CardEntry]:
        """The newest card each routine of the board opened, archived ones too: a routine's id -> its card."""
        sql = "SELECT * FROM cards WHERE id IN (SELECT MAX(id) FROM cards WHERE board=? AND routine != '' GROUP BY routine)"
        return {r["routine"]: _card(r) for r in self._db.execute(sql, (board,))}

    def routines_off(self, board: str) -> set[str]:
        """The routines of the board switched off on this machine."""
        return {r[0] for r in self._db.execute("SELECT routine FROM card_routine_off WHERE board=?", (board,))}

    def set_routine_off(self, board: str, routine: str, since: str | None) -> None:
        """The routine switched off since `since`, or, None, on again. Switching off a routine that is off keeps the first time."""
        if since is None:
            self._db.execute("DELETE FROM card_routine_off WHERE board=? AND routine=?", (board, routine))
        else:
            self._db.execute("INSERT OR IGNORE INTO card_routine_off (board, routine, since) VALUES (?, ?, ?)", (board, routine, since))

    def write(self, e: Entry) -> Entry:
        cur = self._db.execute(
            "INSERT INTO card_journal (card_id, at, actor_kind, actor_ref, kind, text, data, state) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (e.card, e.at, e.actor.kind, e.actor.ref, e.kind, e.text, json.dumps(e.data, ensure_ascii=False), e.state),
        )
        return replace(e, id=int(cur.lastrowid or 0))

    def journal(self, card: int) -> list[Entry]:
        return [_entry(r) for r in self._db.execute("SELECT * FROM card_journal WHERE card_id=? ORDER BY id", (card,))]

    def journals(self, cards: Iterable[int]) -> dict[int, list[Entry]]:
        """The journals of these cards, by number, each in its order (a card without a line is left out). One query."""
        found: dict[int, list[Entry]] = {}
        sql = "SELECT * FROM card_journal WHERE card_id IN (SELECT value FROM json_each(?)) ORDER BY id"
        for r in self._db.execute(sql, (json.dumps(sorted(set(cards))),)):
            e = _entry(r)
            found.setdefault(e.card, []).append(e)
        return found

    def entry(self, card: int, id: int) -> Entry | None:
        r = self._db.execute("SELECT * FROM card_journal WHERE card_id=? AND id=?", (card, id)).fetchone()
        return _entry(r) if r else None

    def in_line(self, cards: Iterable[int]) -> dict[int, tuple[str, str]]:
        """Of `cards`, those told they wait in line: the state and the entry (`state_at`) they were told at."""
        ids = list(cards)
        marks = ",".join("?" * len(ids))
        sql = f"SELECT card_id, state, state_at FROM card_in_line WHERE card_id IN ({marks})"
        return {int(r[0]): (r[1], r[2]) for r in self._db.execute(sql, ids)}

    def set_in_line(self, card: int, line: tuple[str, str] | None) -> None:
        """The card marked told it waits in line at `(state, state_at)`, or, None, told its turn."""
        if line is None:
            self._db.execute("DELETE FROM card_in_line WHERE card_id=?", (card,))
        else:
            self._db.execute(
                "INSERT INTO card_in_line (card_id, state, state_at) VALUES (?, ?, ?)"
                " ON CONFLICT(card_id) DO UPDATE SET state=excluded.state, state_at=excluded.state_at",
                (card, *line),
            )

    def stage_told(self, cards: Iterable[int]) -> dict[int, tuple[str, str]]:
        """Of `cards`, those told to the stage master of their state: the state and the entry (`state_at`) they were told at."""
        ids = list(cards)
        marks = ",".join("?" * len(ids))
        sql = f"SELECT card_id, state, state_at FROM card_stage_told WHERE card_id IN ({marks})"
        return {int(r[0]): (r[1], r[2]) for r in self._db.execute(sql, ids)}

    def set_stage_told(self, card: int, told: tuple[str, str]) -> None:
        """The card marked told to its state's stage master, at `(state, state_at)`."""
        self._db.execute(
            "INSERT INTO card_stage_told (card_id, state, state_at) VALUES (?, ?, ?)"
            " ON CONFLICT(card_id) DO UPDATE SET state=excluded.state, state_at=excluded.state_at",
            (card, *told),
        )

    def watched(self, board: str) -> dict[int, str]:
        """The cards of the board kept by a task master, each with its name (archived cards too: freeing them is the pass's)."""
        sql = "SELECT w.card_id, w.watcher FROM card_watch w JOIN cards c ON c.id = w.card_id WHERE c.board = ?"
        return {int(r[0]): r[1] for r in self._db.execute(sql, (board,))}

    def watch_ended(self, board: str, ends: Iterable[str]) -> list[int]:
        """The cards of the board kept by a task master that are archived or at one of these end states: their places are free."""
        ends = list(ends)
        sql = (
            "SELECT w.card_id FROM card_watch w JOIN cards c ON c.id = w.card_id WHERE c.board = ?"
            " AND (c.archived_at IS NOT NULL OR c.state IN (SELECT value FROM json_each(?)))"
        )
        return [int(r[0]) for r in self._db.execute(sql, (board, json.dumps(ends)))]

    def watch_told(self, cards: Iterable[int]) -> dict[int, str]:
        """Of `cards`, those told to their task master: the stop (its `since`) they were last told of."""
        ids = list(cards)
        sql = "SELECT card_id, since FROM card_watch_told WHERE card_id IN (SELECT value FROM json_each(?))"
        return {int(r[0]): r[1] for r in self._db.execute(sql, (json.dumps(ids),))}

    def set_watch(self, card: int, watcher: str, since: str) -> None:
        """The card kept by `watcher`, told of its stop `since`."""
        self._db.execute(
            "INSERT INTO card_watch (card_id, watcher) VALUES (?, ?) ON CONFLICT(card_id) DO UPDATE SET watcher=excluded.watcher",
            (card, watcher),
        )
        self._db.execute(
            "INSERT INTO card_watch_told (card_id, since) VALUES (?, ?) ON CONFLICT(card_id) DO UPDATE SET since=excluded.since",
            (card, since),
        )

    def clear_watch(self, cards: Iterable[int]) -> None:
        """These cards no longer kept: their places in the pool are free."""
        ids = json.dumps(list(cards))
        self._db.execute("DELETE FROM card_watch WHERE card_id IN (SELECT value FROM json_each(?))", (ids,))
        self._db.execute("DELETE FROM card_watch_told WHERE card_id IN (SELECT value FROM json_each(?))", (ids,))

    def paused(self, cards: Iterable[int]) -> dict[int, tuple[str, str]]:
        """Of `cards`, those put aside by the Director: since when, and why."""
        sql = "SELECT card_id, since, reason FROM card_pause WHERE card_id IN (SELECT value FROM json_each(?))"
        return {int(r[0]): (r[1], r[2]) for r in self._db.execute(sql, (json.dumps(list(cards)),))}

    def set_pause(self, card: int, since: str, reason: str) -> None:
        """The card put aside `since`, for `reason`, with nothing held for its orchestrator yet."""
        self._db.execute("INSERT INTO card_pause (card_id, since, reason) VALUES (?, ?, ?)", (card, since, reason))

    def hold(self, card: int, text: str) -> bool:
        """`text` kept for the card's orchestrator, told when the card resumes; False: the card is not in pause."""
        row = self._db.execute("SELECT held FROM card_pause WHERE card_id = ?", (card,)).fetchone()
        if row is None:
            return False
        held = [*json.loads(row[0]), text]
        self._db.execute("UPDATE card_pause SET held = ? WHERE card_id = ?", (json.dumps(held), card))
        return True

    def clear_pause(self, card: int) -> list[str]:
        """The card back at work: what was held for its orchestrator, in order (none when it was not in pause)."""
        row = self._db.execute("SELECT held FROM card_pause WHERE card_id = ?", (card,)).fetchone()
        self._db.execute("DELETE FROM card_pause WHERE card_id = ?", (card,))
        return [str(x) for x in json.loads(row[0])] if row else []

    def progress(self, cards: Iterable[int]) -> dict[int, Entry]:
        """The last progress line of each of these cards' journals (a card that has none is left out)."""
        ids = list(cards)
        if not ids:
            return {}
        marks = ",".join("?" * len(ids))
        sql = (
            "SELECT * FROM card_journal WHERE id IN"
            f" (SELECT MAX(id) FROM card_journal WHERE card_id IN ({marks}) AND kind = 'progress' GROUP BY card_id)"
        )
        return {r["card_id"]: _entry(r) for r in self._db.execute(sql, ids)}

    def spoken(self, cards: Iterable[int], kinds: Iterable[str]) -> dict[int, str]:
        """When each of these cards' journals last took a line of one of these kinds (a card that has none is left out)."""
        ids, kinds = list(cards), list(kinds)
        if not ids or not kinds:
            return {}
        sql = (
            "SELECT card_id, at FROM card_journal WHERE id IN (SELECT MAX(id) FROM card_journal"
            " WHERE card_id IN (SELECT value FROM json_each(?)) AND kind IN (SELECT value FROM json_each(?)) GROUP BY card_id)"
        )
        return {r["card_id"]: r["at"] for r in self._db.execute(sql, (json.dumps(ids), json.dumps(kinds)))}

    def weighed(self, cards: Iterable[int], kinds: Iterable[str]) -> dict[int, list[Entry]]:
        """The lines of these kinds in these cards' journals, in order: what their boards read."""
        ids, kinds = list(cards), list(kinds)
        found: dict[int, list[Entry]] = {c: [] for c in ids}
        if ids:
            sql = (
                "SELECT * FROM card_journal WHERE card_id IN (SELECT value FROM json_each(?))"
                " AND kind IN (SELECT value FROM json_each(?)) ORDER BY id"
            )
            for r in self._db.execute(sql, (json.dumps(ids), json.dumps(kinds))):
                found[r["card_id"]].append(_entry(r))
        return found

    def lines(
        self, *, card: int = 0, board: str = "", state: str = "", actor: Caller | None = None, before: int = 0, limit: int
    ) -> tuple[list[Entry], bool]:
        """The last `limit` lines of the journals in scope written before the line `before` (0: the latest), in the journal's order, and
        whether older ones remain. The scope: one card's journal, its board's cards' (archived ones too), the lines written at a state,
        those an actor wrote; nothing: every card's."""
        terms: list[str] = []
        args: list[Any] = []
        if card:
            terms.append("card_id=?")
            args.append(card)
        if board:
            terms.append("card_id IN (SELECT id FROM cards WHERE board=?)")
            args.append(board)
        if state:
            terms.append("state=?")
            args.append(state)
        if actor is not None:
            terms.append("actor_kind=? AND actor_ref=?")
            args += [actor.kind, actor.ref]
        if before:
            terms.append("id<?")
            args.append(before)
        where = (" WHERE " + " AND ".join(terms)) if terms else ""
        rows = self._db.execute(f"SELECT * FROM card_journal{where} ORDER BY id DESC LIMIT ?", [*args, limit + 1]).fetchall()
        return [_entry(r) for r in reversed(rows[:limit])], len(rows) > limit

    def cards(self, ids: Iterable[int]) -> dict[int, CardEntry]:
        """These cards, by number (those that do not exist are left out)."""
        rows = self._db.execute("SELECT * FROM cards WHERE id IN (SELECT value FROM json_each(?))", (json.dumps(sorted(set(ids))),))
        return {r["id"]: _card(r) for r in rows}


def _entry(r: sqlite3.Row) -> Entry:
    actor = Caller(r["actor_kind"], r["actor_ref"])
    return Entry(r["card_id"], r["at"], actor, r["kind"], r["text"], r["id"], json.loads(r["data"]), r["state"])


def _card(r: sqlite3.Row) -> CardEntry:
    return CardEntry(
        id=r["id"],
        title=r["title"],
        brief=r["brief"],
        board=r["board"],
        state=r["state"],
        state_at=r["state_at"],
        created_at=r["created_at"],
        updated_at=r["updated_at"],
        requester=Caller(r["requester_kind"], r["requester_ref"]),
        archived_at=r["archived_at"],
        type=r["type"],
        issue=r["issue"],
        routine=r["routine"],
    )
