"""store: the Card brick's tables in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`), rows in and out as the
brick's dataclasses. It writes only its own tables: `cards` and `card_journal` (the append-only journal of each card). The file's
machinery (WAL, migrations, transactions, `:memory:` for a test) is the kernel's `Ledger`.

    store.card(12)                         # by its number, or None
    store.listed(board="self", query="x")  # newest first, a page of them
    store.tally()                          # how many cards not archived, by board, type and state"""

from __future__ import annotations

import sqlite3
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

# A card has a type, one of its board's (ADR 0019); "": none, on no board or born before types.
SCHEMA_V3 = """
    ALTER TABLE cards ADD COLUMN type TEXT NOT NULL DEFAULT '';
"""

# What a search looks into: the title and the brief.
_SEARCHED = ("title", "brief")


def _where(board: str, state: str, query: str, archived: bool | None, type: str = "") -> tuple[str, list[Any]]:
    terms: list[str] = []
    args: list[Any] = []
    if archived is not None:
        terms.append("archived_at IS NOT NULL" if archived else "archived_at IS NULL")
    for column, value in (("board", board), ("state", state), ("type", type)):
        if value:
            terms.append(f"{column}=?")
            args.append(value)
    if query:
        terms.append("(" + " OR ".join(f"instr(lower({c}), lower(?)) > 0" for c in _SEARCHED) + ")")
        args += [query] * len(_SEARCHED)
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
            "INSERT INTO cards (title, brief, board, state, type, created_at, updated_at, requester_kind, requester_ref)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (c.title, c.brief, c.board, c.state, c.card_type, c.created_at, c.updated_at, c.requester.kind, c.requester.ref),
        )
        return replace(c, id=int(cur.lastrowid or 0))

    def set_state(self, id: int, state: str, at: str) -> None:
        self._db.execute("UPDATE cards SET state=?, updated_at=? WHERE id=?", (state, at, id))

    def set_type(self, id: int, type: str, at: str) -> None:
        self._db.execute("UPDATE cards SET type=?, updated_at=? WHERE id=?", (type, at, id))

    def archive(self, id: int, at: str) -> None:
        self._db.execute("UPDATE cards SET archived_at=?, updated_at=? WHERE id=?", (at, at, id))

    def listed(
        self,
        *,
        board: str = "",
        state: str = "",
        query: str = "",
        archived: bool | None = False,
        type: str = "",
        limit: int = 0,
        offset: int = 0,
    ) -> list[CardEntry]:
        """The cards, newest first; `archived` False (the default) or True keeps only the cards not archived or the archived ones, None
        all of them."""
        where, args = _where(board, state, query, archived, type)
        page = " LIMIT ? OFFSET ?" if limit or offset else ""
        args += [limit or -1, offset] if page else []
        return [_card(r) for r in self._db.execute(f"SELECT * FROM cards{where} ORDER BY id DESC{page}", args)]

    def counted(self, *, board: str = "", state: str = "", query: str = "", archived: bool | None = False, type: str = "") -> int:
        where, args = _where(board, state, query, archived, type)
        return int(self._db.execute(f"SELECT COUNT(*) FROM cards{where}", args).fetchone()[0])

    def tally(self) -> list[tuple[str, str, str, int]]:
        """How many cards not archived there are, by board, type and state: one query, grouped."""
        rows = self._db.execute("SELECT board, type, state, COUNT(*) AS n FROM cards WHERE archived_at IS NULL GROUP BY board, type, state")
        return [(r["board"], r["type"], r["state"], int(r["n"])) for r in rows]

    def write(self, e: Entry) -> Entry:
        cur = self._db.execute(
            "INSERT INTO card_journal (card_id, at, actor_kind, actor_ref, kind, text) VALUES (?, ?, ?, ?, ?, ?)",
            (e.card, e.at, e.actor.kind, e.actor.ref, e.kind, e.text),
        )
        return replace(e, id=int(cur.lastrowid or 0))

    def journal(self, card: int) -> list[Entry]:
        rows = self._db.execute("SELECT * FROM card_journal WHERE card_id=? ORDER BY id", (card,))
        return [Entry(r["card_id"], r["at"], Caller(r["actor_kind"], r["actor_ref"]), r["kind"], r["text"], r["id"]) for r in rows]


def _card(r: sqlite3.Row) -> CardEntry:
    return CardEntry(
        id=r["id"],
        title=r["title"],
        brief=r["brief"],
        board=r["board"],
        state=r["state"],
        card_type=r["type"],
        created_at=r["created_at"],
        updated_at=r["updated_at"],
        requester=Caller(r["requester_kind"], r["requester_ref"]),
        archived_at=r["archived_at"],
    )
