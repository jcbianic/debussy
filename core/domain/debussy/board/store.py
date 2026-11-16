"""store: the Board brick's tables in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`), rows in and out as the
brick's dataclasses. It writes only its own tables: `boards`, that a board exists, who made it, and its **active definition**, the last
valid text of its file (a file edited into a mistake leaves the board on it); `board_repository_clones`, the path designated for the clone of a board's repository (`''` its default one; `board_clones` is no longer read nor written),
a path of this machine (kept out of the versioned file, and designated as the board is asked for, before it exists);
`board_capacity`, how many cards a board lets work at once, set on this machine too; `board_queue_share`, how many of its jobs the queue lets run at once (ADR 0052); `board_pause`, a board paused, since when, set on this machine too; `board_preset`, the last preset applied to it; `board_issue_groups`, a board's issue groups and
their filters, set on this machine too (ADR 0029), in the order they were first set; `board_journal`, the append-only journal of each
board, each line typed and signed. The file's machinery is the kernel's `Ledger`.

    store.board("self")            # by its id, or None
    store.listed(query="livr")     # by id, a page of them
    store.journal("self")          # its lines, oldest first"""

from __future__ import annotations

import sqlite3
from contextlib import AbstractContextManager
from typing import Any

from debussy.board.model import IssueGroup
from debussy.board.records import BoardEntry, BoardLine
from debussy.kernel.caller import Caller
from debussy.kernel.sqlite import Ledger

# The brick's part of the ledger's history: each constant is one entry of `debussy.schema.MIGRATIONS`. A change of this table is a
# new constant here and a new entry at the end of that tuple, never an edit of an old one.
SCHEMA_V1 = """
    CREATE TABLE boards (
      id TEXT PRIMARY KEY, name TEXT NOT NULL, definition TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
      requester_kind TEXT NOT NULL CHECK (requester_kind IN ('director', 'session', 'engine')),
      requester_ref TEXT NOT NULL DEFAULT '');
"""

SCHEMA_V2 = """
    CREATE TABLE board_clones (board TEXT PRIMARY KEY, path TEXT NOT NULL);
"""

# A board's issue groups: what a card may be armed from, by their filters; the machine's, not the versioned file's (ADR 0029).
SCHEMA_V3 = """
    CREATE TABLE board_issue_groups (
      board TEXT NOT NULL, id TEXT NOT NULL, label TEXT NOT NULL, state TEXT NOT NULL, assignee TEXT NOT NULL DEFAULT '',
      milestone TEXT NOT NULL DEFAULT '', PRIMARY KEY (board, id));
"""

# A board's capacity: how many cards work at once, set on this machine too; a board with no row has none (no limit).
SCHEMA_V4 = """
    CREATE TABLE board_capacity (board TEXT PRIMARY KEY, capacity INTEGER NOT NULL CHECK (capacity > 0));
"""

# A board's capacity for one of its states: how many cards may be at it at once, set on this machine too; a state with no row has none.
SCHEMA_V6 = """
    CREATE TABLE board_state_capacity (
      board TEXT NOT NULL, state TEXT NOT NULL, capacity INTEGER NOT NULL CHECK (capacity > 0), PRIMARY KEY (board, state));
"""

# A state's pause: since when no card is placed at it that was not there already, set on this machine too; a state with no row is not paused.
SCHEMA_V8 = """
    ALTER TABLE board_issue_groups ADD COLUMN status TEXT NOT NULL DEFAULT '';
"""

SCHEMA_V7 = """
    CREATE TABLE board_state_pause (board TEXT NOT NULL, state TEXT NOT NULL, since TEXT NOT NULL, PRIMARY KEY (board, state));
"""

# A board's share of the queue (ADR 0052): how many of the jobs its sessions ask to run may run at once, set on this machine too, as its capacity
# is; a board with no row has no share (only the instance's cap holds its jobs).
SCHEMA_V10 = """
    CREATE TABLE board_queue_share (board TEXT PRIMARY KEY, share INTEGER NOT NULL CHECK (share > 0));
"""

# A board's pause (ADR 0048): since when it starts no card nor routine, set on this machine too, beside its capacity, which it leaves as it is; a
# board with no row is not paused.
SCHEMA_V9 = """
    CREATE TABLE board_pause (board TEXT PRIMARY KEY, since TEXT NOT NULL);
"""

# The last preset applied to a board (ADR 0054), by its id in the file, set on this machine too; a board with no row has had none.
SCHEMA_V11 = """
    CREATE TABLE board_preset (board TEXT PRIMARY KEY, preset TEXT NOT NULL);
"""

# The path designated for a repository's clone of a board (ADR 0056), set on this machine too: `repository` is '' for the board's default
# repository (a role, not an id: the file may rename or change it), else the id of a connected one. The paths designated before it were the
# default repository's: they are taken over. `board_clones` stays as it was, no longer read nor written.
SCHEMA_V12 = """
    CREATE TABLE board_repository_clones (
      board TEXT NOT NULL, repository TEXT NOT NULL, path TEXT NOT NULL, PRIMARY KEY (board, repository));
    INSERT OR IGNORE INTO board_repository_clones (board, repository, path) SELECT board, '', path FROM board_clones;
"""

# The repository an issue group reads (ADR 0056), by its id in the board, set on this machine too: '' is the board's default repository, a role and
# not an id, as in `board_repository_clones`, so that a group follows the default one if its file renames it. The groups there were are the default's.
SCHEMA_V13 = """
    ALTER TABLE board_issue_groups ADD COLUMN repository TEXT NOT NULL DEFAULT '';
"""

# A board's journal: what happened to it, each line signed by who declared it. Its first line is the board registered: the boards there
# before it are given theirs, signed by who registered them, when they did.
SCHEMA_V5 = """
    CREATE TABLE board_journal (
      id INTEGER PRIMARY KEY AUTOINCREMENT, board TEXT NOT NULL REFERENCES boards(id), at TEXT NOT NULL,
      actor_kind TEXT NOT NULL CHECK (actor_kind IN ('director', 'session', 'engine')), actor_ref TEXT NOT NULL DEFAULT '',
      kind TEXT NOT NULL, text TEXT NOT NULL DEFAULT '');
    CREATE INDEX board_journal_board ON board_journal(board, id);
    INSERT INTO board_journal (board, at, actor_kind, actor_ref, kind, text)
      SELECT id, created_at, requester_kind, requester_ref, 'created', name FROM boards ORDER BY created_at, id;
"""

# What a search looks into: the id and the name.
_SEARCHED = ("id", "name")


def _where(query: str) -> tuple[str, list[Any]]:
    if not query:
        return "", []
    return " WHERE (" + " OR ".join(f"instr(lower({c}), lower(?)) > 0" for c in _SEARCHED) + ")", [query] * len(_SEARCHED)


class BoardStore:
    def __init__(self, ledger: Ledger):
        self._ledger = ledger
        self._db = ledger.db

    def transaction(self) -> AbstractContextManager[None]:
        """One write transaction on the ledger (BEGIN IMMEDIATE), kept whole or not at all."""
        return self._ledger.transaction()

    def board(self, id: str) -> BoardEntry | None:
        r = self._db.execute("SELECT * FROM boards WHERE id=?", (id,)).fetchone()
        return _board(r) if r else None

    def add(self, b: BoardEntry) -> None:
        self._db.execute(
            "INSERT INTO boards (id, name, definition, created_at, updated_at, requester_kind, requester_ref) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (b.id, b.name, b.definition, b.created_at, b.updated_at, b.requester.kind, b.requester.ref),
        )

    def adopt(self, id: str, name: str, definition: str, at: str) -> None:
        self._db.execute("UPDATE boards SET name=?, definition=?, updated_at=? WHERE id=?", (name, definition, at, id))

    def clone(self, id: str, repository: str = "") -> str:
        """The path designated for the clone of the board's repository (`repository` "": its default one), or "" for none."""
        r = self._db.execute("SELECT path FROM board_repository_clones WHERE board=? AND repository=?", (id, repository)).fetchone()
        return str(r[0]) if r else ""

    def designate(self, id: str, path: str, repository: str = "") -> None:
        """The clone of the board's repository at `path`; "" designates none."""
        if path:
            self._db.execute(
                "INSERT INTO board_repository_clones (board, repository, path) VALUES (?, ?, ?)"
                " ON CONFLICT(board, repository) DO UPDATE SET path=excluded.path",
                (id, repository, path),
            )
        else:
            self._db.execute("DELETE FROM board_repository_clones WHERE board=? AND repository=?", (id, repository))

    def capacity(self, id: str) -> int:
        """How many cards the board lets work at once, or 0 for no limit."""
        r = self._db.execute("SELECT capacity FROM board_capacity WHERE board=?", (id,)).fetchone()
        return int(r[0]) if r else 0

    def set_capacity(self, id: str, n: int) -> None:
        """The board's capacity at `n`; 0 lifts it."""
        if n:
            self._db.execute(
                "INSERT INTO board_capacity (board, capacity) VALUES (?, ?) ON CONFLICT(board) DO UPDATE SET capacity=excluded.capacity",
                (id, n),
            )
        else:
            self._db.execute("DELETE FROM board_capacity WHERE board=?", (id,))

    def queue_share(self, id: str) -> int:
        """How many of the board's jobs the queue lets run at once, or 0 for no share."""
        r = self._db.execute("SELECT share FROM board_queue_share WHERE board=?", (id,)).fetchone()
        return int(r[0]) if r else 0

    def set_queue_share(self, id: str, n: int) -> None:
        """The board's share of the queue at `n`; 0 lifts it."""
        if n:
            self._db.execute(
                "INSERT INTO board_queue_share (board, share) VALUES (?, ?) ON CONFLICT(board) DO UPDATE SET share=excluded.share", (id, n)
            )
        else:
            self._db.execute("DELETE FROM board_queue_share WHERE board=?", (id,))

    def board_paused(self, id: str) -> str:
        """Since when the board is paused (a time of the clock), or "" when it is not."""
        r = self._db.execute("SELECT since FROM board_pause WHERE board=?", (id,)).fetchone()
        return str(r[0]) if r else ""

    def set_board_pause(self, id: str, since: str) -> None:
        """The board paused since `since`; an empty `since` lifts the pause. A pause already there keeps its time."""
        if since:
            self._db.execute("INSERT OR IGNORE INTO board_pause (board, since) VALUES (?, ?)", (id, since))
        else:
            self._db.execute("DELETE FROM board_pause WHERE board=?", (id,))

    def preset(self, id: str) -> str:
        """The last preset applied to the board, or "" for none."""
        r = self._db.execute("SELECT preset FROM board_preset WHERE board=?", (id,)).fetchone()
        return str(r[0]) if r else ""

    def set_preset(self, id: str, preset: str) -> None:
        """`preset` the last applied to the board."""
        self._db.execute(
            "INSERT INTO board_preset (board, preset) VALUES (?, ?) ON CONFLICT(board) DO UPDATE SET preset=excluded.preset", (id, preset)
        )

    def state_capacity(self, id: str) -> dict[str, int]:
        """How many cards the board lets be at each of its states at once, for the states that have a limit."""
        return {r[0]: int(r[1]) for r in self._db.execute("SELECT state, capacity FROM board_state_capacity WHERE board=?", (id,))}

    def set_state_capacity(self, id: str, state: str, n: int) -> None:
        """The capacity of the board's `state` at `n`; 0 lifts it."""
        if n:
            self._db.execute(
                "INSERT INTO board_state_capacity (board, state, capacity) VALUES (?, ?, ?)"
                " ON CONFLICT(board, state) DO UPDATE SET capacity=excluded.capacity",
                (id, state, n),
            )
        else:
            self._db.execute("DELETE FROM board_state_capacity WHERE board=? AND state=?", (id, state))

    def state_pause(self, id: str) -> dict[str, str]:
        """The board's states that are paused, with since when (a time of the clock)."""
        return {r[0]: str(r[1]) for r in self._db.execute("SELECT state, since FROM board_state_pause WHERE board=?", (id,))}

    def set_state_pause(self, id: str, state: str, since: str) -> None:
        """The `state` paused since `since`; an empty `since` lifts the pause. A pause already there keeps its time."""
        if since:
            self._db.execute("INSERT OR IGNORE INTO board_state_pause (board, state, since) VALUES (?, ?, ?)", (id, state, since))
        else:
            self._db.execute("DELETE FROM board_state_pause WHERE board=? AND state=?", (id, state))

    def groups(self, board: str) -> list[IssueGroup]:
        """The board's issue groups, in the order they were first set: the first is the default."""
        sql = "SELECT id, label, state, assignee, milestone, status, repository FROM board_issue_groups WHERE board=? ORDER BY rowid"
        return [IssueGroup(*r) for r in self._db.execute(sql, (board,))]

    def set_group(self, board: str, g: IssueGroup) -> None:
        """The board's group `g.id` set to `g`: a new one comes last, one set again keeps its place."""
        self._db.execute(
            "INSERT INTO board_issue_groups (board, id, label, state, assignee, milestone, status, repository) VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
            " ON CONFLICT(board, id) DO UPDATE SET label=excluded.label, state=excluded.state, assignee=excluded.assignee,"
            " milestone=excluded.milestone, status=excluded.status, repository=excluded.repository",
            (board, g.id, g.label, g.state, g.assignee, g.milestone, g.status, g.repository),
        )

    def drop_group(self, board: str, id: str) -> bool:
        """The board's group `id` removed; False when there was none."""
        return self._db.execute("DELETE FROM board_issue_groups WHERE board=? AND id=?", (board, id)).rowcount > 0

    def write(self, line: BoardLine) -> BoardLine:
        """A line at the end of its board's journal; the line returned has its place."""
        cur = self._db.execute(
            "INSERT INTO board_journal (board, at, actor_kind, actor_ref, kind, text) VALUES (?, ?, ?, ?, ?, ?)",
            (line.board, line.at, line.actor.kind, line.actor.ref, line.kind, line.text),
        )
        return BoardLine(line.board, line.at, line.actor, line.kind, line.text, cur.lastrowid)

    def journal(self, id: str) -> list[BoardLine]:
        return [_line(r) for r in self._db.execute("SELECT * FROM board_journal WHERE board=? ORDER BY id", (id,))]

    def purge(self, id: str) -> None:
        """The board's own rows removed, its journal and its settings with them: what is left of a board that is deleted."""
        for table in (
            "board_journal",
            "board_repository_clones",
            "board_capacity",
            "board_state_capacity",
            "board_state_pause",
            "board_queue_share",
            "board_pause",
            "board_preset",
            "board_issue_groups",
        ):
            self._db.execute(f"DELETE FROM {table} WHERE board=?", (id,))
        self._db.execute("DELETE FROM boards WHERE id=?", (id,))

    def ids(self) -> set[str]:
        return {r[0] for r in self._db.execute("SELECT id FROM boards")}

    def listed(self, *, query: str = "", limit: int = 0, offset: int = 0) -> list[BoardEntry]:
        where, args = _where(query)
        page = " LIMIT ? OFFSET ?" if limit or offset else ""
        args += [limit or -1, offset] if page else []
        return [_board(r) for r in self._db.execute(f"SELECT * FROM boards{where} ORDER BY id{page}", args)]

    def counted(self, *, query: str = "") -> int:
        where, args = _where(query)
        return int(self._db.execute(f"SELECT COUNT(*) FROM boards{where}", args).fetchone()[0])


def _board(r: sqlite3.Row) -> BoardEntry:
    return BoardEntry(
        id=r["id"],
        name=r["name"],
        definition=r["definition"],
        created_at=r["created_at"],
        updated_at=r["updated_at"],
        requester=Caller(r["requester_kind"], r["requester_ref"]),
    )


def _line(r: sqlite3.Row) -> BoardLine:
    return BoardLine(r["board"], r["at"], Caller(r["actor_kind"], r["actor_ref"]), r["kind"], r["text"], r["id"])
