"""store: the module Artefact's table in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`), rows in and out as its
dataclasses. It writes only its own table, `artifacts`: one row per deposit, known by its owner (opaque, `<kind>:<ref>`) and its place,
the place of its line in that owner's journal (ADR 0060). It opens no transaction: a row is written in its owner's.

    store.add("ticket:12", artifact)   # a row, in the owner's transaction
    store.of("ticket:12")              # its rows, by place
    store.of_each(["ticket:12", …])    # the rows of each, in one query
    store.prune("ticket:12", [3], 9)   # the files of these gone, said at place 9"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Sequence

from debussy.artifact.model import Artifact, content, held
from debussy.kernel.caller import Caller, Owner, pair
from debussy.kernel.sqlite import PAIRS, Ledger, pairs

# One entry of `schema.MIGRATIONS` each, never edited once shipped. What every form shares is a column, what one form alone carries is `content` (JSON); no number of its own: an artifact is known by its owner and its place.
SCHEMA_V1 = """
    CREATE TABLE artifacts (
      owner_kind TEXT NOT NULL, owner_ref TEXT NOT NULL, place INTEGER NOT NULL, at TEXT NOT NULL,
      actor_kind TEXT NOT NULL, actor_ref TEXT NOT NULL DEFAULT '',
      type TEXT NOT NULL, name TEXT NOT NULL, file TEXT NOT NULL DEFAULT '', url TEXT NOT NULL DEFAULT '',
      token TEXT NOT NULL DEFAULT '', interactive INTEGER NOT NULL DEFAULT 0, content TEXT NOT NULL DEFAULT '{}',
      commit_sha TEXT NOT NULL DEFAULT '', commit_at TEXT NOT NULL DEFAULT '', pruned INTEGER NOT NULL DEFAULT 0,
      PRIMARY KEY (owner_kind, owner_ref, place));
"""

_READ = (
    "SELECT owner_kind, owner_ref, place, at, actor_kind, actor_ref, name, pruned,"
    " type, file, url, token, interactive, content, commit_sha, commit_at FROM artifacts"
)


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
        return self.of_each([owner])[owner]

    def linked(self, type: str, addresses: str) -> list[tuple[str, str]]:
        """The owners (`<kind>:<ref>`) with a deposit of `type` whose address contains `addresses`, each with that address, in order."""
        sql = "SELECT owner_kind, owner_ref, url FROM artifacts WHERE type = ? AND pruned = 0 AND instr(url, ?) > 0 ORDER BY owner_kind, owner_ref, place"
        return [(f"{r['owner_kind']}:{r['owner_ref']}", r["url"]) for r in self._db.execute(sql, (type, addresses))]

    def of_each(self, owners: Iterable[str]) -> dict[str, dict[int, Artifact]]:
        found: dict[str, dict[int, Artifact]] = {o: {} for o in owners}
        sql = f"{_READ} WHERE (owner_kind, owner_ref) IN {PAIRS} ORDER BY owner_kind, owner_ref, place"
        for r in self._db.execute(sql, (pairs(Owner(*pair(o)) for o in found),)):
            kind, ref, place, at, by, who, name, pruned, type, file, url, token, interactive, content, commit, commit_at = r
            deposit = held(type, file, url, token, bool(interactive), content, commit, commit_at)
            found[f"{kind}:{ref}"][place] = Artifact(place, at, Caller(by, who), name, deposit, pruned)
        return found
