"""store: the module Artefact's table in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`), rows in and out as its
dataclasses. It writes only its own table, `artifacts`: one row per deposit, known by its owner (opaque, `<kind>:<ref>`) and its place,
the place of its line in that owner's journal (ADR 0060). It opens no transaction: a row is written in its owner's.

    store.add("ticket:12", artifact)   # a row, in the owner's transaction
    store.of("ticket:12")              # its rows, by place
    store.of_each(["ticket:12", …])    # the rows of each, in one query
    store.prune("ticket:12", [3], 9)   # the files of these gone, said at place 9"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Sequence

from debussy.artifact.model import Artifact, content, held
from debussy.kernel.caller import Caller, pair
from debussy.kernel.sqlite import Ledger

# The module's part of the ledger's history: each constant is one entry of `debussy.schema.MIGRATIONS`, never edited once shipped.
# What every form shares, and what is ordered or grouped on, are columns; what one form alone carries is `content` (JSON). Neither the
# form (read from its declarant at each reading, ADR 0045 D8) nor a version (computed) is kept. No number of its own: an artifact is
# known by its owner and its place, which every reference already names.
SCHEMA_V1 = """
    CREATE TABLE artifacts (
      owner_kind TEXT NOT NULL, owner_ref TEXT NOT NULL, place INTEGER NOT NULL, at TEXT NOT NULL,
      actor_kind TEXT NOT NULL, actor_ref TEXT NOT NULL DEFAULT '',
      type TEXT NOT NULL, name TEXT NOT NULL, file TEXT NOT NULL DEFAULT '', url TEXT NOT NULL DEFAULT '',
      token TEXT NOT NULL DEFAULT '', interactive INTEGER NOT NULL DEFAULT 0, content TEXT NOT NULL DEFAULT '{}',
      commit_sha TEXT NOT NULL DEFAULT '', commit_at TEXT NOT NULL DEFAULT '', pruned INTEGER NOT NULL DEFAULT 0,
      PRIMARY KEY (owner_kind, owner_ref, place));
"""


class ArtifactStore:
    def __init__(self, ledger: Ledger):
        self._ledger = ledger

    @property
    def _db(self) -> sqlite3.Connection:
        return self._ledger.db

    def add(self, owner: str, a: Artifact) -> None:
        d = a.deposit
        self._db.execute(
            "INSERT INTO artifacts (owner_kind, owner_ref, place, at, actor_kind, actor_ref, type, name, file, url, token, interactive,"
            " content, commit_sha, commit_at, pruned) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                *pair(owner),
                a.place,
                a.at,
                a.actor.kind,
                a.actor.ref,
                d.type,
                a.name,
                d.file,
                d.url,
                d.set,
                int(d.interactive),
                content(d),
                d.commit,
                d.commit_at,
                a.pruned,
            ),
        )

    def prune(self, owner: str, places: Sequence[int], at: int) -> None:
        kind, ref = pair(owner)
        self._db.executemany(
            "UPDATE artifacts SET pruned = ? WHERE owner_kind = ? AND owner_ref = ? AND place = ?", [(at, kind, ref, n) for n in places]
        )

    def purge(self, owners: Iterable[str]) -> int:
        """Every row of these owners removed (how many)."""
        return sum(self._db.execute("DELETE FROM artifacts WHERE owner_kind = ? AND owner_ref = ?", pair(o)).rowcount for o in owners)

    def of(self, owner: str) -> dict[int, Artifact]:
        rows = self._db.execute("SELECT * FROM artifacts WHERE owner_kind = ? AND owner_ref = ? ORDER BY place", pair(owner)).fetchall()
        return {r["place"]: _artifact(r) for r in rows}

    def linked(self, type: str, addresses: str) -> list[tuple[str, str]]:
        """The owners (`<kind>:<ref>`) with a deposit of `type` whose address contains `addresses`, each with that address, in order."""
        sql = "SELECT owner_kind, owner_ref, url FROM artifacts WHERE type = ? AND pruned = 0 AND instr(url, ?) > 0 ORDER BY owner_kind, owner_ref, place"
        return [(f"{r['owner_kind']}:{r['owner_ref']}", r["url"]) for r in self._db.execute(sql, (type, addresses))]

    def of_each(self, owners: Iterable[str]) -> dict[str, dict[int, Artifact]]:
        found: dict[str, dict[int, Artifact]] = {o: {} for o in owners}
        sql = (
            "SELECT * FROM artifacts WHERE owner_kind || ':' || owner_ref IN (SELECT value FROM json_each(?))"
            " ORDER BY owner_kind, owner_ref, place"
        )
        for r in self._db.execute(sql, (json.dumps(sorted(found)),)):
            found[f"{r['owner_kind']}:{r['owner_ref']}"][r["place"]] = _artifact(r)
        return found


def _artifact(r: sqlite3.Row) -> Artifact:
    d = held(r["type"], r["file"], r["url"], r["token"], bool(r["interactive"]), r["content"], r["commit_sha"], r["commit_at"])
    return Artifact(r["place"], r["at"], Caller(r["actor_kind"], r["actor_ref"]), r["name"], d, r["pruned"])
