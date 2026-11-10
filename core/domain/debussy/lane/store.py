"""store: the Lane brick's tables in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`), rows in and out as the
brick's dataclasses. It writes only its own tables: `lanes` and `lane_journal` (the append-only journal of each lane, a line signed by
its actor). The file's machinery (WAL, migrations, transactions, `:memory:` for a test) is the kernel's `Ledger`."""

from __future__ import annotations

import sqlite3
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
            "INSERT INTO lanes (id, board, type, title, brief, destination, branch, state, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (lane.id, lane.board, lane.type, lane.title, lane.brief, lane.destination, lane.branch, lane.state, lane.created_at),
        )

    def listed(self, *, board: str = "") -> list[LaneEntry]:
        """The lanes, newest first; those of `board` only when it is given."""
        where, args = (" WHERE board=?", (board,)) if board else ("", ())
        return [_lane(r) for r in self._db.execute(f"SELECT * FROM lanes{where} ORDER BY created_at DESC, rowid DESC", args)]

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
