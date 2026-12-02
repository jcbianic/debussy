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

    def seen(self, id: str, at: str) -> None:
        self._db.execute("UPDATE runners SET seen_at = ? WHERE id = ?", (at, id))

    def add_order(self, runner: str, kind: str, body: str, ref: str, at: str) -> int:
        cursor = self._db.execute("INSERT INTO orders (runner, kind, body, ref, at) VALUES (?, ?, ?, ?, ?)", (runner, kind, body, ref, at))
        assert cursor.lastrowid is not None
        return cursor.lastrowid

    def order(self, id: int) -> sqlite3.Row | None:
        row: sqlite3.Row | None = self._db.execute("SELECT * FROM orders WHERE id = ?", (id,)).fetchone()
        return row

    def pending(self, runner: str, after: int) -> list[sqlite3.Row]:
        return self._db.execute(
            "SELECT * FROM orders WHERE runner = ? AND id > ? AND cancelled_at = '' AND ended_at = '' ORDER BY id", (runner, after)
        ).fetchall()

    def of_ref(self, ref: str) -> list[sqlite3.Row]:
        return self._db.execute("SELECT * FROM orders WHERE ref = ? ORDER BY id", (ref,)).fetchall()

    def take(self, id: int, at: str, secret_hash: str) -> None:
        self._db.execute(
            "UPDATE orders SET taken_at = CASE WHEN taken_at = '' THEN ? ELSE taken_at END, secret_hash = ? WHERE id = ?",
            (at, secret_hash, id),
        )

    def with_secret(self, secret_hash: str) -> sqlite3.Row | None:
        row: sqlite3.Row | None = self._db.execute(
            "SELECT * FROM orders WHERE secret_hash = ? AND ended_at = '' AND cancelled_at = ''", (secret_hash,)
        ).fetchone()
        return row

    def cancel(self, id: int, at: str) -> None:
        self._db.execute("UPDATE orders SET cancelled_at = ? WHERE id = ?", (at, id))

    def end(self, id: int, at: str, report: str) -> None:
        self._db.execute("UPDATE orders SET ended_at = ?, report = ? WHERE id = ?", (at, report, id))

    def retire(self, id: str, at: str) -> None:
        self._db.execute("UPDATE runners SET retired_at = ? WHERE id = ?", (at, id))


# An order (ADR 0106, D2): given in id order by runner, taken once (`secret_hash` is its take's secret, never the secret), ended once.
SCHEMA_V2 = """
    CREATE TABLE orders (
      id INTEGER PRIMARY KEY AUTOINCREMENT, runner TEXT NOT NULL, kind TEXT NOT NULL, body TEXT NOT NULL, ref TEXT NOT NULL,
      at TEXT NOT NULL, taken_at TEXT NOT NULL DEFAULT '', secret_hash TEXT UNIQUE, cancelled_at TEXT NOT NULL DEFAULT '',
      ended_at TEXT NOT NULL DEFAULT '', report TEXT NOT NULL DEFAULT '');
    CREATE INDEX orders_runner ON orders(runner, id);
    CREATE INDEX orders_ref ON orders(ref);
"""
