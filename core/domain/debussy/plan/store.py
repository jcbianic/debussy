"""store: the Plan brick's tables in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`), rows in and out as
`model.Intake`. It writes only its own tables, `plan_intakes`, `plan_features`, `plan_blocks`, `plan_releases` and `plan_definition`.

    store.add(intake) -> int          store.get(n); store.all()          the intakes, in the order the plan keeps (`seq`, then number)
    store.add_feature(f) -> int; store.feature(n); store.features(); store.update_feature(f)   the features, in order (`seq`, then number)
    store.add_release(r) -> int; store.release(n); store.releases(); store.update_release(r)   the releases, in order (`seq`, then number)
    store.update(intake)              store.next_seq()                   store.transaction()
    store.definition() -> (text, problem); store.define(text, problem, at)   the last valid definition of the plan's file"""

from __future__ import annotations

import sqlite3
from contextlib import AbstractContextManager

from debussy.kernel.sqlite import Ledger
from debussy.plan.model import Feature, Intake, Release

# The brick's part of the ledger's history: each constant is one entry of `debussy.schema.MIGRATIONS`. SCHEMA_V1 holds the whole form
# of an intake of the first slice (`card`, `horizon` and `seq` included), so that the pull requests that fill it add no migration.
SCHEMA_V1 = """
    CREATE TABLE plan_intakes (
      id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT NOT NULL, board TEXT NOT NULL DEFAULT '', grp TEXT NOT NULL DEFAULT '',
      type TEXT NOT NULL DEFAULT '', title TEXT NOT NULL, brief TEXT NOT NULL DEFAULT '',
      triage TEXT NOT NULL DEFAULT 'raw' CHECK (triage IN ('raw', 'unclear', 'ready', 'dropped', 'merged')),
      reason TEXT NOT NULL DEFAULT '', done_by INTEGER, merged_into INTEGER REFERENCES plan_intakes(id), card INTEGER,
      horizon TEXT NOT NULL DEFAULT '', seq INTEGER NOT NULL, created_at TEXT NOT NULL, created_by TEXT NOT NULL);
    CREATE UNIQUE INDEX plan_intakes_issue ON plan_intakes(source) WHERE source <> 'idea';
    CREATE TABLE plan_definition (text TEXT NOT NULL, read_at TEXT NOT NULL, problem TEXT NOT NULL DEFAULT '');
"""

# SCHEMA_V2 is the whole form of the second slice (features and dependencies), so that the pull requests that fill it add no migration:
# `plan_blocks` is the dependencies' table, read and written from the next one.
SCHEMA_V2 = """
    CREATE TABLE plan_features (
      id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, destination TEXT NOT NULL DEFAULT '', horizon TEXT NOT NULL DEFAULT '',
      seq INTEGER NOT NULL);
    CREATE TABLE plan_blocks (
      intake INTEGER NOT NULL REFERENCES plan_intakes(id), blocker INTEGER NOT NULL REFERENCES plan_intakes(id),
      PRIMARY KEY (intake, blocker));
    ALTER TABLE plan_intakes ADD COLUMN feature INTEGER REFERENCES plan_features(id);
"""

# SCHEMA_V3 is the whole form of the third slice (releases): a release gathers features, in an order, with an indicative date; delivered, it is frozen.
SCHEMA_V3 = """
    CREATE TABLE plan_releases (
      id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, date TEXT NOT NULL DEFAULT '', horizon TEXT NOT NULL DEFAULT '',
      seq INTEGER NOT NULL, delivered_at TEXT NOT NULL DEFAULT '', delivered_by TEXT NOT NULL DEFAULT '');
    ALTER TABLE plan_features ADD COLUMN release INTEGER REFERENCES plan_releases(id);
"""

# SCHEMA_V4 is the addressee of an intake (card 424): the login of the Director its card is born in the name of, empty for whoever arms it.
SCHEMA_V4 = """
    ALTER TABLE plan_intakes ADD COLUMN addressee TEXT NOT NULL DEFAULT '';
"""

_FIELDS = (
    "source", "board", "grp", "type", "title", "brief", "triage", "reason", "done_by", "merged_into", "card", "horizon", "seq",
    "created_at", "created_by", "feature", "addressee",
)  # fmt: skip


class PlanStore:
    def __init__(self, ledger: Ledger):
        self._ledger = ledger
        self._db = ledger.db

    def transaction(self) -> AbstractContextManager[None]:
        """One write transaction on the ledger (BEGIN IMMEDIATE), kept whole or not at all."""
        return self._ledger.transaction()

    def add(self, i: Intake) -> int:
        marks = ", ".join("?" * len(_FIELDS))
        sql = f"INSERT INTO plan_intakes ({', '.join(_FIELDS)}) VALUES ({marks})"
        return int(self._db.execute(sql, [getattr(i, f_) for f_ in _FIELDS]).lastrowid or 0)

    def get(self, n: int) -> Intake | None:
        r = self._db.execute("SELECT * FROM plan_intakes WHERE id = ?", (n,)).fetchone()
        return _intake(r) if r else None

    def all(self) -> list[Intake]:
        return [_intake(r) for r in self._db.execute("SELECT * FROM plan_intakes ORDER BY seq, id")]

    def add_feature(self, f: Feature) -> int:
        sql = "INSERT INTO plan_features (title, destination, horizon, seq, release) VALUES (?, ?, ?, ?, ?)"
        return int(self._db.execute(sql, (f.title, f.destination, f.horizon, f.seq, f.release)).lastrowid or 0)

    def feature(self, n: int) -> Feature | None:
        r = self._db.execute("SELECT * FROM plan_features WHERE id = ?", (n,)).fetchone()
        return Feature(**dict(r)) if r else None

    def features(self) -> list[Feature]:
        return [Feature(**dict(r)) for r in self._db.execute("SELECT * FROM plan_features ORDER BY seq, id")]

    def update_feature(self, f: Feature) -> None:
        self._db.execute(
            "UPDATE plan_features SET title = ?, destination = ?, horizon = ?, seq = ?, release = ? WHERE id = ?",
            (f.title, f.destination, f.horizon, f.seq, f.release, f.id),
        )

    def add_release(self, r: Release) -> int:
        sql = "INSERT INTO plan_releases (name, date, horizon, seq) VALUES (?, ?, ?, ?)"
        return int(self._db.execute(sql, (r.name, r.date, r.horizon, r.seq)).lastrowid or 0)

    def release(self, n: int) -> Release | None:
        r = self._db.execute("SELECT * FROM plan_releases WHERE id = ?", (n,)).fetchone()
        return Release(**dict(r)) if r else None

    def releases(self) -> list[Release]:
        return [Release(**dict(r)) for r in self._db.execute("SELECT * FROM plan_releases ORDER BY seq, id")]

    def update_release(self, r: Release) -> None:
        self._db.execute(
            "UPDATE plan_releases SET name = ?, date = ?, horizon = ?, seq = ?, delivered_at = ?, delivered_by = ? WHERE id = ?",
            (r.name, r.date, r.horizon, r.seq, r.delivered_at, r.delivered_by, r.id),
        )

    def next_release_seq(self) -> int:
        return int(self._db.execute("SELECT COALESCE(MAX(seq), 0) + 1 FROM plan_releases").fetchone()[0])

    def blocks(self) -> list[tuple[int, int]]:
        """Every dependency, `(intake, blocker)`."""
        return [(r["intake"], r["blocker"]) for r in self._db.execute("SELECT intake, blocker FROM plan_blocks ORDER BY intake, blocker")]

    def set_blockers(self, n: int, blockers: list[int]) -> None:
        self._db.execute("DELETE FROM plan_blocks WHERE intake = ?", (n,))
        self._db.executemany("INSERT INTO plan_blocks (intake, blocker) VALUES (?, ?)", [(n, b) for b in blockers])

    def next_feature_seq(self) -> int:
        return int(self._db.execute("SELECT COALESCE(MAX(seq), 0) + 1 FROM plan_features").fetchone()[0])

    def next_seq(self) -> int:
        return int(self._db.execute("SELECT COALESCE(MAX(seq), 0) + 1 FROM plan_intakes").fetchone()[0])

    def definition(self) -> tuple[str, str]:
        """The last valid definition's text (empty: none read yet) and the problem the file has now (empty: none)."""
        r = self._db.execute("SELECT text, problem FROM plan_definition").fetchone()
        return (r["text"], r["problem"]) if r else ("", "")

    def define(self, text: str, problem: str, at: str) -> None:
        self._db.execute("DELETE FROM plan_definition")
        self._db.execute("INSERT INTO plan_definition (text, read_at, problem) VALUES (?, ?, ?)", (text, at, problem))

    def update(self, i: Intake) -> None:
        sets = ", ".join(f"{f_} = ?" for f_ in _FIELDS)
        self._db.execute(f"UPDATE plan_intakes SET {sets} WHERE id = ?", [*(getattr(i, f_) for f_ in _FIELDS), i.id])


def _intake(r: sqlite3.Row) -> Intake:
    return Intake(id=r["id"], **{f_: r[f_] for f_ in _FIELDS})
