"""store: the Board brick's tables in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`), rows in and out as the
brick's dataclasses. It writes only its own tables: `boards`, that a board exists, who made it, and its **active definition**, the last
valid text of its file (a file edited into a mistake leaves the board on it); `board_repository_clones`, the path designated for the clone of a board's repository (`''` its default one; `board_clones` is no longer read nor written),
a path of this machine (kept out of the versioned file, and designated as the board is asked for, before it exists);
`board_capacity`, how many cards a board lets work at once, set on this machine too; `board_queue_share`, how many of its jobs the queue lets run at once (ADR 0052); `board_pause`, a board paused, since when, set on this machine too; `board_hidden`, the boards a Director hid from their own sidebar, by login (card 287); `board_preset`, the last preset applied to it; `board_issue_groups`, a board's issue groups and
their filters, set on this machine too (ADR 0029), in the order they were first set. A board's journal is no longer its own table: the
module Journal keeps it, as the owner `board:<id>` (ADR 0065, D7). The file's machinery is the kernel's `Ledger`.

    store.board("self")            # by its id, or None
    store.listed(query="livr")     # by id, a page of them"""

from __future__ import annotations

import contextlib
import json
import sqlite3
from collections.abc import Callable, Iterable, Iterator
from contextlib import AbstractContextManager
from contextvars import ContextVar
from typing import Any

from debussy.board.model import IssueGroup, Lot
from debussy.board.records import BoardEntry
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

# The boards' journals handed to the module Journal's table (ADR 0065, D7): each line copied in its order, owned by its board (`board`, its
# id), its state empty (a board has none); no place of `board_journal` is named anywhere, so each line takes a new one, after every line
# written so far. Then the table dropped.
SCHEMA_V14 = """
    INSERT INTO journal (owner_kind, owner_ref, at, actor_kind, actor_ref, kind, text)
    SELECT 'board', board, at, actor_kind, actor_ref, kind, text FROM board_journal ORDER BY id;
    DROP TABLE board_journal;
"""

# The masters are stewards (ADR 0074): the roles of the four posts (`board-master`, `stage-master`, `task-master`, `instance-master`) and
# the names the core composed, `master-<board>` and `master-<board>.N` for the conversations of a board's steward (owner `board`),
# `instance-master` and `.N` for the instance's (owner `instance`), in the assignments and in the sessions they own, so that a steward's
# conversation is found again by its name and an agent keeps its history by version. A session is renamed by its assignment (its name
# is the assignment's): before it, while the assignment still has the old one. The one time Board writes the Agent's and Session's
# tables, as Card's SCHEMA_V20 does: it composed those names, and Agent may not name a brick above it. Neither the journal's lines, nor
# the titles, nor `agent_proposals.agent` (the file the instance still has) are rewritten, and the id of a post's board stays.
SCHEMA_V15 = """
    UPDATE sessions SET name = 'steward-' || substr(name, 8)
      WHERE name LIKE 'master-%' AND owner_kind = 'assignment'
        AND owner_ref IN (SELECT CAST(id AS TEXT) FROM assignments WHERE owner_kind = 'board' AND name LIKE 'master-%');
    UPDATE sessions SET name = 'instance-steward' || substr(name, 16)
      WHERE (name = 'instance-master' OR name LIKE 'instance-master.%') AND owner_kind = 'assignment'
        AND owner_ref IN (
          SELECT CAST(id AS TEXT) FROM assignments
          WHERE owner_kind = 'instance' AND (name = 'instance-master' OR name LIKE 'instance-master.%'));
    UPDATE assignments SET name = 'steward-' || substr(name, 8) WHERE owner_kind = 'board' AND name LIKE 'master-%';
    UPDATE assignments SET name = 'instance-steward' || substr(name, 16)
      WHERE owner_kind = 'instance' AND (name = 'instance-master' OR name LIKE 'instance-master.%');
    UPDATE assignments SET role = replace(role, '-master', '-steward')
      WHERE role IN ('board-master', 'stage-master', 'task-master', 'instance-master');
    UPDATE sessions SET role = replace(role, '-master', '-steward')
      WHERE role IN ('board-master', 'stage-master', 'task-master', 'instance-master');
"""

# The routines a board has switched off on this machine, since when (ADR 0041, D5): a routine with no row is on. Board runs its routines
# (ADR 0065, D5), so the switch is its own: the rows Card kept in `card_off` (`routine:<id>`) are taken over, and leave it. The
# stewards' switches stay Card's until their pass moves up too.
SCHEMA_V16 = """
    CREATE TABLE board_routine_off (board TEXT NOT NULL, routine TEXT NOT NULL, since TEXT NOT NULL, PRIMARY KEY (board, routine));
    INSERT INTO board_routine_off (board, routine, since) SELECT board, substr(what, 9), since FROM card_off WHERE what LIKE 'routine:%';
    DELETE FROM card_off WHERE what LIKE 'routine:%';
"""

# The boards a Director hid from their own sidebar, and since when (card 287): by login, as `cards.director`, so the choice follows them from
# machine to machine. A board with no row is shown: only the hidden ones are kept.
SCHEMA_V17 = """
    CREATE TABLE board_hidden (board TEXT NOT NULL, director TEXT NOT NULL, since TEXT NOT NULL, PRIMARY KEY (board, director));
"""

# The stewards' posts a board has switched off on this machine (`watch`, `stage:<state>`), since when (card 410, T1): a post with no row is on.
# Board runs its stewards, so the switch is its own, as `board_routine_off` is: the rows Card kept in `card_off` that no routine owns are
# taken over, and Card drops its table. No foreign key: a card's number is never reused, a board's rows leave with it.
SCHEMA_V18 = """
    CREATE TABLE board_post_off (board TEXT NOT NULL, post TEXT NOT NULL, since TEXT NOT NULL, PRIMARY KEY (board, post));
    INSERT INTO board_post_off (board, post, since) SELECT board, what, since FROM card_off WHERE what NOT LIKE 'routine:%';
"""

# What Board told its stewards about a card, once per entry (card 410, T2), as `card_told` keeps what the pass of Card tells: `kind` says what (`stage`:
# the entry told to the state's stage steward), `key` the entry, a JSON list (the state and its `state_at`). One row per card and kind. The `board` is
# kept so that a board's proofs are read in one query and leave with it; no foreign key, a card's number is never reused. The `stage` rows of
# `card_told` are taken over with the board of their card, and Card drops them.
SCHEMA_V19 = """
    CREATE TABLE board_told (board TEXT NOT NULL, card_id INTEGER NOT NULL, kind TEXT NOT NULL, key TEXT NOT NULL, PRIMARY KEY (card_id, kind));
    CREATE INDEX board_told_board ON board_told (board, kind);
    INSERT INTO board_told (board, card_id, kind, key)
        SELECT c.board, t.card_id, t.kind, t.key FROM card_told t JOIN cards c ON c.id = t.card_id WHERE t.kind = 'stage' AND c.board != '';
"""

# What Board told its task stewards and judged over its targets (card 410, T3): the proofs `watch` (the stop told, its try) and `target-cost`,
# `target-lead`, `target-stay` join `stage` in `board_told`, and who keeps which card (`card_watch`) becomes `board_watch`, with the board of its card.
# Card drops what it kept: the activity of a card reads them back by `Boards.holding`.
SCHEMA_V20 = """
    CREATE TABLE board_watch (board TEXT NOT NULL, card_id INTEGER PRIMARY KEY, watcher TEXT NOT NULL);
    CREATE INDEX board_watch_board ON board_watch (board);
    INSERT INTO board_watch (board, card_id, watcher)
        SELECT c.board, w.card_id, w.watcher FROM card_watch w JOIN cards c ON c.id = w.card_id WHERE c.board != '';
    INSERT INTO board_told (board, card_id, kind, key)
        SELECT c.board, t.card_id, t.kind, t.key FROM card_told t JOIN cards c ON c.id = t.card_id
        WHERE t.kind IN ('watch', 'target-cost', 'target-lead', 'target-stay') AND c.board != '';
"""

# A group reads pull requests as well as issues (card 442, T4): its `kind` says which (`issues` for the groups there were), and `labels`, which
# a pull request group reads by (joined by a newline), say what it keeps.
SCHEMA_V21 = """
    ALTER TABLE board_issue_groups ADD COLUMN kind TEXT NOT NULL DEFAULT 'issues';
    ALTER TABLE board_issue_groups ADD COLUMN labels TEXT NOT NULL DEFAULT '';
"""

# A board's lots (card 568): the release targets it declares, by their name folded (what makes two spellings one lot), the first spelling kept; the
# machine's, not the versioned file's, in the order they were first set.
SCHEMA_V22 = """
    CREATE TABLE board_lots (
      board TEXT NOT NULL, folded TEXT NOT NULL, name TEXT NOT NULL, goal TEXT NOT NULL DEFAULT '',
      state TEXT NOT NULL DEFAULT 'open' CHECK (state IN ('open', 'landed')), PRIMARY KEY (board, folded));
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
        self._survey: ContextVar[dict[str, dict[Any, Any]] | None] = ContextVar("board_survey", default=None)

    @contextlib.contextmanager
    def surveying(self) -> Iterator[None]:
        """One read that asks of many boards what each keeps in a small table of its own (the row, its capacities, its pauses, what it
        told its stewards): each table is read whole at its first ask and not again until the scope ends, so that the statements do
        not grow with the boards. A scope opened inside another is the outer one. Nothing it reads is written in it."""
        if self._survey.get() is not None:
            yield
            return
        token = self._survey.set({})
        try:
            yield
        finally:
            self._survey.reset(token)

    def _grouped(self, sql: str) -> dict[str, dict[Any, Any]]:
        """The rows of `sql` (board, key, value) as one mapping a board."""
        by: dict[str, dict[Any, Any]] = {}
        for r in self._db.execute(sql):
            by.setdefault(str(r[0]), {})[r[1]] = r[2]
        return by

    def _per_board(self, table: str, one: Callable[[str], Any], whole: Callable[[], dict[Any, Any]], id: str, empty: Any) -> Any:
        """What `one(id)` says, or, in a survey, what the `whole` table says of `id`: read once for every board."""
        seen = self._survey.get()
        if seen is None:
            return one(id)
        if table not in seen:
            seen[table] = whole()
        return seen[table].get(id, empty)

    def transaction(self) -> AbstractContextManager[None]:
        """One write transaction on the ledger (BEGIN IMMEDIATE), kept whole or not at all."""
        return self._ledger.transaction()

    def board(self, id: str) -> BoardEntry | None:
        return self._per_board(  # type: ignore[no-any-return]
            "boards",
            lambda i: ((r := self._db.execute("SELECT * FROM boards WHERE id=?", (i,)).fetchone()) and _board(r)) or None,
            lambda: {r["id"]: _board(r) for r in self._db.execute("SELECT * FROM boards")},
            id,
            None,
        )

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
        return int(
            self._per_board(
                "capacity",
                lambda i: ((r := self._db.execute("SELECT capacity FROM board_capacity WHERE board=?", (i,)).fetchone()) and r[0]) or 0,
                lambda: {str(r[0]): int(r[1]) for r in self._db.execute("SELECT board, capacity FROM board_capacity")},
                id,
                0,
            )
        )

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

    def routines_off(self, id: str) -> set[str]:
        """The routines of the board switched off on this machine, by id."""
        return {str(r[0]) for r in self._db.execute("SELECT routine FROM board_routine_off WHERE board=?", (id,))}

    def set_routine_off(self, id: str, routine: str, since: str) -> None:
        """The routine switched off since `since`; an empty `since` switches it back on. One already off keeps its time."""
        if since:
            self._db.execute("INSERT OR IGNORE INTO board_routine_off (board, routine, since) VALUES (?, ?, ?)", (id, routine, since))
        else:
            self._db.execute("DELETE FROM board_routine_off WHERE board=? AND routine=?", (id, routine))

    def posts_off(self, id: str) -> dict[str, str]:
        """The stewards' posts of the board switched off on this machine (`watch`, `stage:<state>`), since when."""
        return dict(
            self._per_board(
                "post_off",
                lambda i: {str(r[0]): str(r[1]) for r in self._db.execute("SELECT post, since FROM board_post_off WHERE board=?", (i,))},
                lambda: self._grouped("SELECT board, post, since FROM board_post_off"),
                id,
                {},
            )
        )

    def set_post_off(self, id: str, post: str, since: str | None) -> None:
        """The post switched off since `since`, or, None, on again. One already off keeps its first time."""
        if since is None:
            self._db.execute("DELETE FROM board_post_off WHERE board=? AND post=?", (id, post))
        else:
            self._db.execute("INSERT OR IGNORE INTO board_post_off (board, post, since) VALUES (?, ?, ?)", (id, post, since))

    def told(self, id: str, kind: str, cards: Iterable[int] | None = None) -> dict[int, tuple[str, ...]]:
        """What the board's stewards were told of its cards, `kind` by `kind`: the entry (its key's parts) each card was told it at; of `cards` only, when given."""
        found = {
            int(r[0]): tuple(json.loads(r[1]))
            for r in self._db.execute("SELECT card_id, key FROM board_told WHERE board=? AND kind=?", (id, kind))
        }
        return found if cards is None else {c: found[c] for c in cards if c in found}

    def proofs(self, id: str) -> dict[str, dict[int, tuple[str, ...]]]:
        """Every proof of the board, `kind` by `kind`, in one read: what each card was told or judged, and at which entry."""

        def of(rows: Iterable[Any]) -> dict[str, dict[int, tuple[str, ...]]]:
            out: dict[str, dict[int, tuple[str, ...]]] = {}
            for r in rows:
                out.setdefault(r[0], {})[int(r[1])] = tuple(json.loads(r[2]))
            return out

        def whole() -> dict[Any, Any]:
            by: dict[str, list[Any]] = {}
            for r in self._db.execute("SELECT board, kind, card_id, key FROM board_told"):
                by.setdefault(r[0], []).append(r[1:])
            return {b: of(rows) for b, rows in by.items()}

        return self._per_board(  # type: ignore[no-any-return]
            "told", lambda i: of(self._db.execute("SELECT kind, card_id, key FROM board_told WHERE board=?", (i,))), whole, id, {}
        )

    def set_told(self, id: str, card: int, kind: str, key: tuple[str, ...] | None) -> None:
        """The card marked told what `kind` says at `key`, or, None, no more."""
        if key is None:
            self._db.execute("DELETE FROM board_told WHERE card_id=? AND kind=?", (card, kind))
        else:
            self._db.execute(
                "INSERT INTO board_told (board, card_id, kind, key) VALUES (?, ?, ?, ?) ON CONFLICT(card_id, kind) DO UPDATE SET board=excluded.board, key=excluded.key",
                (id, card, kind, json.dumps(list(key))),
            )

    def watchers(self, id: str) -> dict[int, str]:
        """The cards of the board kept by a task steward, each with its name (archived cards too: freeing them is the pass's)."""
        return dict(
            self._per_board(
                "watch",
                lambda i: {int(r[0]): str(r[1]) for r in self._db.execute("SELECT card_id, watcher FROM board_watch WHERE board=?", (i,))},
                lambda: {
                    b: {int(c): str(w) for c, w in rows.items()}
                    for b, rows in self._grouped("SELECT board, card_id, watcher FROM board_watch").items()
                },
                id,
                {},
            )
        )

    def set_watch(self, id: str, card: int, watcher: str) -> None:
        """The card kept by `watcher`."""
        self._db.execute(
            "INSERT INTO board_watch (board, card_id, watcher) VALUES (?, ?, ?) ON CONFLICT(card_id) DO UPDATE SET board=excluded.board, watcher=excluded.watcher",
            (id, card, watcher),
        )

    def clear_watch(self, cards: Iterable[int]) -> None:
        """These cards no longer kept, nor told of a stop: their places in the pool are free."""
        ids = json.dumps(list(cards))
        self._db.execute("DELETE FROM board_watch WHERE card_id IN (SELECT value FROM json_each(?))", (ids,))
        self._db.execute("DELETE FROM board_told WHERE kind = 'watch' AND card_id IN (SELECT value FROM json_each(?))", (ids,))

    def board_paused(self, id: str) -> str:
        """Since when the board is paused (a time of the clock), or "" when it is not."""
        return str(
            self._per_board(
                "pause",
                lambda i: ((r := self._db.execute("SELECT since FROM board_pause WHERE board=?", (i,)).fetchone()) and r[0]) or "",
                lambda: {str(r[0]): str(r[1]) for r in self._db.execute("SELECT board, since FROM board_pause")},
                id,
                "",
            )
        )

    def boards_paused(self) -> set[str]:
        """The boards that are paused, in one read."""
        return {str(r[0]) for r in self._db.execute("SELECT board FROM board_pause")}

    def set_board_pause(self, id: str, since: str) -> None:
        """The board paused since `since`; an empty `since` lifts the pause. A pause already there keeps its time."""
        if since:
            self._db.execute("INSERT OR IGNORE INTO board_pause (board, since) VALUES (?, ?)", (id, since))
        else:
            self._db.execute("DELETE FROM board_pause WHERE board=?", (id,))

    def hidden(self, login: str) -> set[str]:
        """The boards this Director hid from their sidebar: one read for the whole list."""
        return {r[0] for r in self._db.execute("SELECT board FROM board_hidden WHERE director=?", (login,))}

    def set_hidden(self, board: str, login: str, since: str) -> None:
        """The board hidden from `login`'s sidebar since `since`; an empty `since` shows it again. One already hidden keeps its time."""
        if since:
            self._db.execute("INSERT OR IGNORE INTO board_hidden (board, director, since) VALUES (?, ?, ?)", (board, login, since))
        else:
            self._db.execute("DELETE FROM board_hidden WHERE board=? AND director=?", (board, login))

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
        return {
            k: int(v)
            for k, v in self._per_board(
                "state_capacity",
                lambda i: dict(self._db.execute("SELECT state, capacity FROM board_state_capacity WHERE board=?", (i,)).fetchall()),
                lambda: self._grouped("SELECT board, state, capacity FROM board_state_capacity"),
                id,
                {},
            ).items()
        }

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
        return {
            k: str(v)
            for k, v in self._per_board(
                "state_pause",
                lambda i: dict(self._db.execute("SELECT state, since FROM board_state_pause WHERE board=?", (i,)).fetchall()),
                lambda: self._grouped("SELECT board, state, since FROM board_state_pause"),
                id,
                {},
            ).items()
        }

    def set_state_pause(self, id: str, state: str, since: str) -> None:
        """The `state` paused since `since`; an empty `since` lifts the pause. A pause already there keeps its time."""
        if since:
            self._db.execute("INSERT OR IGNORE INTO board_state_pause (board, state, since) VALUES (?, ?, ?)", (id, state, since))
        else:
            self._db.execute("DELETE FROM board_state_pause WHERE board=? AND state=?", (id, state))

    def groups(self, board: str) -> list[IssueGroup]:
        """The board's issue groups, in the order they were first set: the first is the default."""
        sql = "SELECT id, label, state, assignee, milestone, status, repository, kind, labels FROM board_issue_groups WHERE board=? ORDER BY rowid"
        return [
            IssueGroup(r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], tuple(r[8].split("\n")) if r[8] else ())
            for r in self._db.execute(sql, (board,))
        ]

    def set_group(self, board: str, g: IssueGroup) -> None:
        """The board's group `g.id` set to `g`: a new one comes last, one set again keeps its place."""
        self._db.execute(
            "INSERT INTO board_issue_groups (board, id, label, state, assignee, milestone, status, repository, kind, labels)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
            " ON CONFLICT(board, id) DO UPDATE SET label=excluded.label, state=excluded.state, assignee=excluded.assignee,"
            " milestone=excluded.milestone, status=excluded.status, repository=excluded.repository, kind=excluded.kind, labels=excluded.labels",
            (board, g.id, g.label, g.state, g.assignee, g.milestone, g.status, g.repository, g.kind, "\n".join(g.labels)),
        )

    def drop_group(self, board: str, id: str) -> bool:
        """The board's group `id` removed; False when there was none."""
        return self._db.execute("DELETE FROM board_issue_groups WHERE board=? AND id=?", (board, id)).rowcount > 0

    def lots(self, board: str) -> list[Lot]:
        """The board's lots, the open ones first, each group in the order they were first set."""
        sql = "SELECT name, goal, state FROM board_lots WHERE board=? ORDER BY state='landed', rowid"
        return [Lot(r[0], r[1], r[2]) for r in self._db.execute(sql, (board,))]

    def lot(self, board: str, folded: str) -> Lot | None:
        """The board's lot of this folded name, or None."""
        r = self._db.execute("SELECT name, goal, state FROM board_lots WHERE board=? AND folded=?", (board, folded)).fetchone()
        return Lot(r[0], r[1], r[2]) if r else None

    def set_lot(self, board: str, folded: str, lot: Lot) -> None:
        """The board's lot of this folded name set to `lot`: a new one comes last, one set again keeps its place and its first spelling."""
        self._db.execute(
            "INSERT INTO board_lots (board, folded, name, goal, state) VALUES (?, ?, ?, ?, ?)"
            " ON CONFLICT(board, folded) DO UPDATE SET goal=excluded.goal, state=excluded.state",
            (board, folded, lot.name, lot.goal, lot.state),
        )

    def drop_lot(self, board: str, folded: str) -> bool:
        """The board's lot of this folded name removed; False when there was none."""
        return self._db.execute("DELETE FROM board_lots WHERE board=? AND folded=?", (board, folded)).rowcount > 0

    def purge(self, id: str) -> None:
        """The board's own rows removed, its settings with them: what is left of a board that is deleted. Its journal is the module
        Journal's, purged by the caller in the same transaction."""
        for table in (
            "board_repository_clones",
            "board_capacity",
            "board_state_capacity",
            "board_state_pause",
            "board_queue_share",
            "board_pause",
            "board_preset",
            "board_issue_groups",
            "board_lots",
            "board_routine_off",
            "board_post_off",
            "board_told",
            "board_watch",
            "board_hidden",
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
