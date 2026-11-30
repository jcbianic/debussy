"""store: the module Runners's table in Debussy's one ledger (see `debussy.schema`). It writes only its own table, `runners`."""

from __future__ import annotations

import sqlite3

from debussy.kernel.sqlite import Ledger

# One live runner a Director at most (the partial index); the Hub's row is the shared work, `director = ''`, never retired.
SCHEMA_V1 = """
    CREATE TABLE runners (
      id TEXT PRIMARY KEY, director TEXT NOT NULL, name TEXT NOT NULL, joined_at TEXT NOT NULL, seen_at TEXT NOT NULL DEFAULT '',
      retired_at TEXT NOT NULL DEFAULT '', protocol INTEGER NOT NULL, ready TEXT NOT NULL DEFAULT '{}', token_hash TEXT NOT NULL DEFAULT '');
    CREATE UNIQUE INDEX runners_director ON runners(director) WHERE director <> '' AND retired_at = '';
    INSERT INTO runners (id, director, name, joined_at, protocol) VALUES ('', '', '', replace(datetime('now'), ' ', 'T') || 'Z', 1);
"""


class RunnerStore:
    def __init__(self, ledger: Ledger):
        self._ledger = ledger

    @property
    def _db(self) -> sqlite3.Connection:
        return self._ledger.db

    def all(self) -> list[sqlite3.Row]:
        return self._db.execute("SELECT * FROM runners ORDER BY joined_at, id").fetchall()

    def get(self, id: str) -> sqlite3.Row | None:
        row: sqlite3.Row | None = self._db.execute("SELECT * FROM runners WHERE id = ?", (id,)).fetchone()
        return row

    def live_of(self, director: str) -> sqlite3.Row | None:
        row: sqlite3.Row | None = self._db.execute("SELECT * FROM runners WHERE director = ? AND retired_at = ''", (director,)).fetchone()
        return row

    def add(self, id: str, director: str, name: str, at: str, protocol: int, token_hash: str) -> None:
        self._db.execute(
            "INSERT INTO runners (id, director, name, joined_at, protocol, token_hash) VALUES (?, ?, ?, ?, ?, ?)",
            (id, director, name, at, protocol, token_hash),
        )

    def renew(self, id: str, name: str, protocol: int, token_hash: str) -> None:
        self._db.execute("UPDATE runners SET name = ?, protocol = ?, token_hash = ? WHERE id = ?", (name, protocol, token_hash, id))

    def retire(self, id: str, at: str) -> None:
        self._db.execute("UPDATE runners SET retired_at = ? WHERE id = ?", (at, id))
