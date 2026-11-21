"""store: the module Ids's table in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`). It writes only its own table,
`ids`, and opens no transaction: an id is inscribed in the caller's, or in one the service opens for it.

    store.has("k7m2qx")                  # the kind it was inscribed under, or None
    store.add("k7m2qx", "thing", at)     # inscribed; a second inscription of an id is the ledger's refusal"""

from __future__ import annotations

import sqlite3

from debussy.kernel.sqlite import Ledger

# The module's part of the ledger's history: each constant is one entry of `debussy.schema.MIGRATIONS`, never edited once shipped. An id
# is one for the whole registry, whatever its kind: the primary key.
SCHEMA_V1 = """
    CREATE TABLE ids (id TEXT PRIMARY KEY, kind TEXT NOT NULL, at TEXT NOT NULL);
"""

# The ids a ledger from before the emission (ADR 0076) is given, drawn in SQL for each board of `boards` and each agent it cites (a role
# of an assignment or of a session, an agent a proposal was made for, an agent that owns an assignment), but those already emitted. The
# correspondence stays in `id_rekey` for the step that rewrites the files. A draw (a letter, five symbols: `ids.model.draw`) that meets
# another or an id of the registry is the primary key's refusal: the migration fails, replays at the next start, and the update goes back
# by itself (ADR 0064). A migration is SQL and cannot call the kernel's clock: `at` is the stamp's shape, written in SQL once, here.
_DRAW = " || ".join(
    ["substr('abcdefghjkmnpqrstvwxyz', 1 + abs(random() % 22), 1)"]
    + ["substr('0123456789abcdefghjkmnpqrstvwxyz', 1 + abs(random() % 32), 1)"] * 5
)
SCHEMA_V2 = f"""
    CREATE TABLE id_rekey (
      kind TEXT NOT NULL, old TEXT NOT NULL, new TEXT NOT NULL UNIQUE, PRIMARY KEY (kind, old));
    INSERT INTO id_rekey (kind, old, new)
      SELECT kind, old, {_DRAW} FROM (
        SELECT 'board' AS kind, id AS old FROM boards
        UNION SELECT 'agent', role FROM assignments WHERE role <> ''
        UNION SELECT 'agent', role FROM sessions WHERE role <> ''
        UNION SELECT 'agent', agent FROM agent_proposals WHERE agent <> ''
        UNION SELECT 'agent', owner_ref FROM assignments WHERE owner_kind = 'agent' AND owner_ref <> ''
      ) WHERE old NOT IN (SELECT id FROM ids);
    INSERT INTO ids (id, kind, at) SELECT new, kind, replace(datetime('now'), ' ', 'T') || 'Z' FROM id_rekey;
"""


class IdStore:
    def __init__(self, ledger: Ledger):
        self._ledger = ledger

    @property
    def _db(self) -> sqlite3.Connection:
        return self._ledger.db

    def has(self, id: str) -> str | None:
        row = self._db.execute("SELECT kind FROM ids WHERE id = ?", (id,)).fetchone()
        return None if row is None else str(row["kind"])

    def holds(self, kind: str) -> bool:
        return self._db.execute("SELECT 1 FROM ids WHERE kind = ? LIMIT 1", (kind,)).fetchone() is not None

    def add(self, id: str, kind: str, at: str) -> None:
        self._db.execute("INSERT INTO ids (id, kind, at) VALUES (?, ?, ?)", (id, kind, at))

    def rekeyed(self) -> dict[str, dict[str, str]]:
        """What the migration that gave the ids left: the new id of each old one, by kind."""
        found: dict[str, dict[str, str]] = {}
        for r in self._db.execute("SELECT kind, old, new FROM id_rekey ORDER BY kind, old"):
            found.setdefault(str(r["kind"]), {})[str(r["old"])] = str(r["new"])
        return found

    def settle(self) -> None:
        self._db.execute("DELETE FROM id_rekey")
