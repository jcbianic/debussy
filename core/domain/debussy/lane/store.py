"""store: the Lane brick's tables in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`), rows in and out as the
brick's dataclasses. It writes only its own tables: `lanes`, `lane_journal` (the append-only journal of each lane, a line signed by
its actor) and `lane_cards` (which cards a lane holds, an index of its journal). The file's machinery (WAL, migrations, transactions, `:memory:` for a test) is the kernel's `Ledger`."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from contextlib import AbstractContextManager
from dataclasses import replace

from debussy.kernel.caller import Caller
from debussy.kernel.sqlite import Ledger
from debussy.lane.model import Entry, LaneEntry

# The brick's part of the ledger's history: each constant is one entry of `debussy.schema.MIGRATIONS`, never edited once shipped.
SCHEMA_V1 = """
    CREATE TABLE lanes (
      id TEXT PRIMARY KEY, board TEXT NOT NULL, type TEXT NOT NULL, title TEXT NOT NULL, brief TEXT NOT NULL DEFAULT '',
      destination TEXT NOT NULL DEFAULT '', branch TEXT NOT NULL, state TEXT NOT NULL, created_at TEXT NOT NULL);
    CREATE INDEX lanes_board ON lanes(board);
    CREATE TABLE lane_journal (
      id INTEGER PRIMARY KEY AUTOINCREMENT, lane_id TEXT NOT NULL REFERENCES lanes(id) ON DELETE CASCADE, at TEXT NOT NULL,
      actor_kind TEXT NOT NULL CHECK (actor_kind IN ('director', 'session', 'engine')), actor_ref TEXT NOT NULL DEFAULT '',
      kind TEXT NOT NULL, text TEXT NOT NULL DEFAULT '');
    CREATE INDEX lane_journal_lane ON lane_journal(lane_id, id);
"""
# A lane is archived, never destroyed: when, or NULL while it is not (its journal says who and why).
SCHEMA_V2 = "ALTER TABLE lanes ADD COLUMN archived_at TEXT;"
# Which cards a lane holds: the index of its `joined` and `left` lines, written in their transaction. `seen`: the last state of the card
# the lane has settled (told to its orchestrator, or one it is not woken for); empty until the lane's pass first reads it.
SCHEMA_V3 = """
    CREATE TABLE lane_cards (
      lane_id TEXT NOT NULL REFERENCES lanes(id) ON DELETE CASCADE, card INTEGER NOT NULL, seen TEXT NOT NULL DEFAULT '',
      PRIMARY KEY (lane_id, card));
    CREATE INDEX lane_cards_card ON lane_cards(card);
"""
# `seen`: the last state of the lane (or `@archived`) settled toward the orchestrator of the lane it lands in, as `lane_cards.seen` is for
# a card; a lane already there is settled at its state.
SCHEMA_V4 = """
    ALTER TABLE lanes ADD COLUMN seen TEXT NOT NULL DEFAULT '';
    UPDATE lanes SET seen = CASE WHEN archived_at IS NULL THEN state ELSE '@archived' END;
"""


class LaneStore:
    def __init__(self, ledger: Ledger):
        self._ledger = ledger
        self._db = ledger.db

    def transaction(self) -> AbstractContextManager[None]:
        """One write transaction on the ledger (BEGIN IMMEDIATE): what is read inside is not changed by another process before the
        commit, and everything written is kept whole, or not at all."""
        return self._ledger.transaction()

    def lane(self, id: str) -> LaneEntry | None:
        r = self._db.execute("SELECT * FROM lanes WHERE id=?", (id,)).fetchone()
        return _lane(r) if r else None

    def add_lane(self, lane: LaneEntry) -> None:
        self._db.execute(
            "INSERT INTO lanes (id, board, type, title, brief, destination, branch, state, created_at, seen)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (lane.id, lane.board, lane.type, lane.title, lane.brief, lane.destination, lane.branch, lane.state, lane.created_at, lane.seen),
        )

    def set_state(self, id: str, state: str) -> None:
        self._db.execute("UPDATE lanes SET state=? WHERE id=?", (state, id))

    def archive(self, id: str, at: str) -> None:
        self._db.execute("UPDATE lanes SET archived_at=? WHERE id=?", (at, id))

    def landing_in(self, id: str) -> list[str]:
        """The state of each lane not archived that lands in lane `id`: what the board reads of it for a condition `{ lanes }`."""
        rows = self._db.execute("SELECT state FROM lanes WHERE destination=? AND archived_at IS NULL ORDER BY rowid", (id,))
        return [r["state"] for r in rows]

    def holds(self, id: str) -> list[int]:
        """The numbers of the cards lane `id` holds, in the order they joined."""
        return [r["card"] for r in self._db.execute("SELECT card FROM lane_cards WHERE lane_id=? ORDER BY rowid", (id,))]

    def lanes_of(self, cards: Iterable[int]) -> dict[int, str]:
        """The lane not archived each of these cards is in (those in none are left out; a card is in one at most)."""
        rows = self._db.execute(
            "SELECT c.card, c.lane_id FROM lane_cards c JOIN lanes l ON l.id=c.lane_id"
            " WHERE l.archived_at IS NULL AND c.card IN (SELECT value FROM json_each(?))",
            (json.dumps(sorted(set(cards))),),
        )
        return {r["card"]: r["lane_id"] for r in rows}

    def add_card(self, id: str, card: int, seen: str = "") -> None:
        self._db.execute("INSERT OR IGNORE INTO lane_cards (lane_id, card, seen) VALUES (?, ?, ?)", (id, card, seen))

    def held(self) -> dict[str, dict[int, str]]:
        """What each lane not archived holds, with each card's `seen` (the pass's read of the cards)."""
        found: dict[str, dict[int, str]] = {}
        rows = self._db.execute(
            "SELECT c.lane_id, c.card, c.seen FROM lane_cards c JOIN lanes l ON l.id=c.lane_id WHERE l.archived_at IS NULL ORDER BY c.rowid"
        )
        for r in rows:
            found.setdefault(r["lane_id"], {})[r["card"]] = r["seen"]
        return found

    def set_seen(self, id: str, cards: dict[int, str]) -> None:
        """Each card settled at the state it is given (a card the lane no longer holds is left alone)."""
        self._db.executemany("UPDATE lane_cards SET seen=? WHERE lane_id=? AND card=?", [(s, id, c) for c, s in cards.items()])

    def landed(self) -> list[LaneEntry]:
        """The lanes that land in another, those not archived and those archived since they were settled, oldest first."""
        rows = self._db.execute("SELECT * FROM lanes WHERE destination!='' AND (archived_at IS NULL OR seen!='@archived') ORDER BY rowid")
        return [_lane(r) for r in rows]

    def set_lane_seen(self, lanes: dict[str, str]) -> None:
        self._db.executemany("UPDATE lanes SET seen=? WHERE id=?", [(s, i) for i, s in lanes.items()])

    def remove_card(self, id: str, card: int) -> None:
        self._db.execute("DELETE FROM lane_cards WHERE lane_id=? AND card=?", (id, card))

    def listed(self, *, board: str = "", include_archived: bool = False) -> list[LaneEntry]:
        """The lanes not archived, newest first (`include_archived`: the archived ones too); those of `board` only when it is given."""
        where: list[str] = []
        if board:
            where.append("board=?")
        if not include_archived:
            where.append("archived_at IS NULL")
        clause = f" WHERE {' AND '.join(where)}" if where else ""
        rows = self._db.execute(f"SELECT * FROM lanes{clause} ORDER BY created_at DESC, rowid DESC", (board,) if board else ())
        return [_lane(r) for r in rows]

    def purge(self, board: str) -> list[str]:
        """Every lane of the board removed, archived ones too, with its journal and its roster (they go with it): their ids."""
        gone = [r["id"] for r in self._db.execute("SELECT id FROM lanes WHERE board=?", (board,))]
        for table in ("lane_cards", "lane_journal"):
            self._db.execute(f"DELETE FROM {table} WHERE lane_id IN (SELECT value FROM json_each(?))", (json.dumps(gone),))
        self._db.execute("DELETE FROM lanes WHERE board=?", (board,))
        return gone

    def counted(self, board: str) -> int:
        """How many lanes the board has, archived ones too."""
        return int(self._db.execute("SELECT COUNT(*) FROM lanes WHERE board=?", (board,)).fetchone()[0])

    def write(self, e: Entry) -> Entry:
        cur = self._db.execute(
            "INSERT INTO lane_journal (lane_id, at, actor_kind, actor_ref, kind, text) VALUES (?, ?, ?, ?, ?, ?)",
            (e.lane, e.at, e.actor.kind, e.actor.ref, e.kind, e.text),
        )
        return replace(e, id=int(cur.lastrowid or 0))

    def journal(self, lane: str) -> list[Entry]:
        return [_entry(r) for r in self._db.execute("SELECT * FROM lane_journal WHERE lane_id=? ORDER BY id", (lane,))]


def _entry(r: sqlite3.Row) -> Entry:
    return Entry(r["lane_id"], r["at"], Caller(r["actor_kind"], r["actor_ref"]), r["kind"], r["text"], r["id"])


def _lane(r: sqlite3.Row) -> LaneEntry:
    return LaneEntry(**dict(r))  # the columns are the fields
