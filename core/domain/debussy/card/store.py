"""store: the Card brick's tables in Debussy's one ledger (`runtime/debussy.sqlite`, see `debussy.schema`), rows in and out as the
brick's dataclasses. It writes only its own tables: `cards`, and what Card keeps of each beside it (in line, told, watched, paused,
its stewards switched off; a routine's switch is Board's, ADR 0065 D5). A card's journal is the module Journal's table (ADR 0062), written through it; `card_journal`, named by
the migrations below, is the table it was until SCHEMA_V14 handed its lines over. The file's machinery (WAL, migrations, transactions,
`:memory:` for a test) is the kernel's `Ledger`.

    store.card(12)                         # by its number, or None
    store.listed(board="self", query="x")  # newest first, a page of them"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import replace
from functools import cache
from itertools import islice
from typing import Any, Literal

from debussy.card.model import CardEntry, fold
from debussy.kernel.caller import Caller
from debussy.kernel.sqlite import Ledger

# One entry of `schema.MIGRATIONS` each: a change of these tables is a new constant here and a new entry at the end of that tuple, never an edit of an old one. A card's journal goes with the card.
SCHEMA_V1 = """
    CREATE TABLE cards (
      id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, brief TEXT NOT NULL DEFAULT '',
      board TEXT NOT NULL DEFAULT '', state TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
      requester_kind TEXT NOT NULL CHECK (requester_kind IN ('director', 'session', 'engine')),
      requester_ref TEXT NOT NULL DEFAULT '');
    CREATE INDEX cards_board ON cards(board, state);
    CREATE TABLE card_journal (
      id INTEGER PRIMARY KEY AUTOINCREMENT, card_id INTEGER NOT NULL REFERENCES cards(id) ON DELETE CASCADE, at TEXT NOT NULL,
      actor_kind TEXT NOT NULL CHECK (actor_kind IN ('director', 'session', 'engine')), actor_ref TEXT NOT NULL DEFAULT '',
      kind TEXT NOT NULL, text TEXT NOT NULL DEFAULT '');
    CREATE INDEX card_journal_card ON card_journal(card_id, id);
"""

# A card is archived, never deleted: `archived_at` takes it out of the default lists and off its board.
SCHEMA_V2 = """
    ALTER TABLE cards ADD COLUMN archived_at TEXT;
"""

# A deposit and a decision are lines of the journal, with their data (ADR 0021): no table beside the journal to keep in step with it.
SCHEMA_V3 = """
    ALTER TABLE card_journal ADD COLUMN data TEXT NOT NULL DEFAULT '{}';
"""

# A card's type on its board, fixed at creation (ADR 0022); empty for a card of before, which takes its board's first.
SCHEMA_V4 = """
    ALTER TABLE cards ADD COLUMN type TEXT NOT NULL DEFAULT '';
"""

# The entry into the state has its own column (ADR 0023), since `updated_at` moves with archiving too; filled from the journal's last `state` line.
SCHEMA_V5 = """
    ALTER TABLE cards ADD COLUMN state_at TEXT NOT NULL DEFAULT '';
    UPDATE cards SET state_at = COALESCE(
      (SELECT at FROM card_journal j WHERE j.card_id = cards.id AND j.kind = 'state' ORDER BY j.id DESC LIMIT 1), '');
"""

# Each line keeps the state the card was at once it was written, so a journal is read at any scope; the lines already written get the state of the last `state` line up to them.
SCHEMA_V6 = """
    ALTER TABLE card_journal ADD COLUMN state TEXT NOT NULL DEFAULT '';
    UPDATE card_journal SET state = COALESCE((
      SELECT s.text FROM card_journal AS s
      WHERE s.card_id = card_journal.card_id AND s.kind = 'state' AND s.id <= card_journal.id ORDER BY s.id DESC LIMIT 1), '');
    CREATE INDEX card_journal_state ON card_journal(state, id);
"""

# The issue a card was armed from, fixed at creation; empty for any other.
SCHEMA_V7 = """
    ALTER TABLE cards ADD COLUMN issue TEXT NOT NULL DEFAULT '';
    CREATE INDEX cards_issue ON cards(issue) WHERE issue != '';
"""

# A card told it waits in line at a state, for the entry it was told at (`state_at`); the row stays until it is told its turn, so each is told once.
SCHEMA_V8 = """
    CREATE TABLE card_in_line (
      card_id INTEGER PRIMARY KEY REFERENCES cards(id) ON DELETE CASCADE, state TEXT NOT NULL, state_at TEXT NOT NULL);
"""

# A card told to the stage steward of the state it entered, once per entry.
SCHEMA_V9 = """
    CREATE TABLE card_stage_told (
      card_id INTEGER PRIMARY KEY REFERENCES cards(id) ON DELETE CASCADE, state TEXT NOT NULL, state_at TEXT NOT NULL);
"""

# The routine of its board a card was opened by (ADR 0041), fixed at creation; and the routines switched off on this machine, since when: a routine with no row is on.
SCHEMA_V10 = """
    ALTER TABLE cards ADD COLUMN routine TEXT NOT NULL DEFAULT '';
    CREATE INDEX cards_routine ON cards(board, routine) WHERE routine != '';
    CREATE TABLE card_routine_off (board TEXT NOT NULL, routine TEXT NOT NULL, since TEXT NOT NULL, PRIMARY KEY (board, routine));
"""

# The task steward that keeps a card stalled once (ADR 0046): the agent's name, until the card ends, which frees its place in the pool; and the stop it was last told of. One row per card.
SCHEMA_V11 = """
    CREATE TABLE card_watch (card_id INTEGER PRIMARY KEY REFERENCES cards(id) ON DELETE CASCADE, watcher TEXT NOT NULL);
    CREATE TABLE card_watch_told (card_id INTEGER PRIMARY KEY REFERENCES cards(id) ON DELETE CASCADE, since TEXT NOT NULL);
"""

# A card put aside by the Director (ADR 0059): since when, why, and what was said to its handler meanwhile (a JSON list of texts, told in one message when it resumes). A row is a card in pause; resuming deletes it.
SCHEMA_V12 = """
    CREATE TABLE card_pause (
      card_id INTEGER PRIMARY KEY REFERENCES cards(id) ON DELETE CASCADE, since TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '',
      held TEXT NOT NULL DEFAULT '[]');
"""

# The deposits already written, handed to the module Artefact's table (ADR 0060, D9): one row per `artifact` line, the pruned ones marked with the place of the `pruned` line that named them. The lines keep their data, frozen: a line of the journal is never rewritten.
SCHEMA_V13 = """
    INSERT INTO artifacts (owner_kind, owner_ref, place, at, actor_kind, actor_ref, type, name, file, url, token, interactive, content,
      commit_sha, commit_at)
    SELECT 'card', CAST(card_id AS TEXT), id, at, actor_kind, actor_ref, COALESCE(json_extract(data, '$.type'), ''), text,
      COALESCE(json_extract(data, '$.file'), ''), COALESCE(json_extract(data, '$.url'), ''), COALESCE(json_extract(data, '$.set'), ''),
      json_extract(data, '$.interactive') IS NOT NULL,
      json_patch(json_patch(
        CASE WHEN json_extract(data, '$.questions') IS NULL THEN '{}'
          ELSE json_object('questions', json(json_extract(data, '$.questions'))) END,
        CASE WHEN json_extract(data, '$.plan') IS NULL THEN '{}' ELSE json_object('plan', json(json_extract(data, '$.plan'))) END),
        CASE WHEN json_extract(data, '$.key') IS NULL THEN '{}' ELSE json_object('shot', json_object(
          'key', json_extract(data, '$.key'), 'description', COALESCE(json_extract(data, '$.description'), ''),
          'side', json_extract(data, '$.side'), 'config', COALESCE(json_extract(data, '$.config'), ''),
          'expect', COALESCE(json_extract(data, '$.expect'), ''), 'ref', COALESCE(json_extract(data, '$.ref'), ''))) END),
      COALESCE(json_extract(data, '$.commit'), ''), COALESCE(json_extract(data, '$.commit_at'), '')
    FROM card_journal WHERE kind = 'artifact';
    UPDATE artifacts SET pruned = COALESCE((
      SELECT MAX(p.id) FROM card_journal AS p, json_each('[' || COALESCE(json_extract(p.data, '$.lines'), '') || ']') AS x
      WHERE p.kind = 'pruned' AND CAST(p.card_id AS TEXT) = artifacts.owner_ref AND x.value = artifacts.place), 0)
    WHERE owner_kind = 'card';
"""

# The cards' journals handed to the module Journal's table (ADR 0062): every line copied at its place (`id`), the sequence carried over so the next place follows the last one ever given; then the table dropped. No line is rewritten: each keeps its place, which artifacts, answers, comments and prunings name.
SCHEMA_V14 = """
    INSERT INTO journal (id, owner_kind, owner_ref, at, actor_kind, actor_ref, kind, text, data, state)
    SELECT id, 'card', CAST(card_id AS TEXT), at, actor_kind, actor_ref, kind, text, data, state FROM card_journal ORDER BY id;
    INSERT INTO sqlite_sequence (name, seq) SELECT 'journal', 0 WHERE NOT EXISTS (SELECT 1 FROM sqlite_sequence WHERE name = 'journal');
    UPDATE sqlite_sequence SET seq = MAX(seq, COALESCE((SELECT seq FROM sqlite_sequence WHERE name = 'card_journal'), 0))
    WHERE name = 'journal';
    DROP TABLE card_journal;
"""

# What the pass told about a card, once per entry, in one table (ADR 0065): `kind` says what (`line`: waits in line at a state; `stage`: the entry told to the state's stage steward; `wake`: told to whom its state wakes; `watch`: the stop told to a task steward; `children`: the parent told a gate that reads its sub-cards opened, ADR 0069), `key` the entry it was told at, a JSON list. One row per card and kind.
# A state that names a stage steward and wakes a post tells both. The rows of `card_in_line`, `card_stage_told` and `card_watch_told` are copied (a stage row stands for a wake too: neither is told again for an entry already told); those tables are left, no longer read, and a later migration drops them.
SCHEMA_V15 = """
    CREATE TABLE card_told (
      card_id INTEGER NOT NULL REFERENCES cards(id) ON DELETE CASCADE, kind TEXT NOT NULL, key TEXT NOT NULL, PRIMARY KEY (card_id, kind));
    INSERT INTO card_told (card_id, kind, key) SELECT card_id, 'line', json_array(state, state_at) FROM card_in_line;
    INSERT INTO card_told (card_id, kind, key) SELECT card_id, 'stage', json_array(state, state_at) FROM card_stage_told;
    INSERT INTO card_told (card_id, kind, key) SELECT card_id, 'wake', json_array(state, state_at) FROM card_stage_told;
    INSERT INTO card_told (card_id, kind, key) SELECT card_id, 'watch', json_array(since) FROM card_watch_told;
"""

# The tables SCHEMA_V15 copied into `card_told`, dropped.
SCHEMA_V16 = """
    DROP TABLE card_in_line;
    DROP TABLE card_stage_told;
    DROP TABLE card_watch_told;
"""

# The card a card was born of by a split (ADR 0069), fixed at birth; 0: none. No list of sub-cards is kept: they are read by this column.
SCHEMA_V17 = """
    ALTER TABLE cards ADD COLUMN parent INTEGER NOT NULL DEFAULT 0;
    CREATE INDEX cards_parent ON cards(parent) WHERE parent != 0;
"""

# What this machine switched off, one row per board and what: a routine (`routine:<id>`), the guard's task stewards (`watch`) or a state's stage steward (`stage:<state>`); `since` the instant. The routines already off are copied; `card_routine_off` is left, no longer read, and a later migration drops it.
SCHEMA_V18 = """
    CREATE TABLE card_off (board TEXT NOT NULL, what TEXT NOT NULL, since TEXT NOT NULL, PRIMARY KEY (board, what));
    INSERT INTO card_off (board, what, since) SELECT board, 'routine:' || routine, since FROM card_routine_off;
"""

# The table SCHEMA_V18 copied into `card_off`, dropped.
SCHEMA_V19 = """
    DROP TABLE card_routine_off;
"""

# The card's orchestrator is its handler (ADR 0073): the role the core gives it (`HANDLER_ROLE`) takes the new word in the assignments and the sessions it was written on, so that a card's assignment and an agent's history by version are found again. The one time Card writes the Agent's and Session's tables, as Agent's first migration did: neither the journal's lines nor `agent_proposals.agent` are rewritten.
SCHEMA_V20 = """
    UPDATE assignments SET role = 'card-handler' WHERE role = 'card-orchestrator';
    UPDATE sessions SET role = 'card-handler' WHERE role = 'card-orchestrator';
"""


# The files a card is created with (ADR 0080): the names its media keeps them under, one per line, as `messages.files` does.
SCHEMA_V21 = """
    ALTER TABLE cards ADD COLUMN brief_files TEXT NOT NULL DEFAULT '';
"""

# The agent a card makes learn (ADR 0042, D8), fixed at creation; empty for any other.
SCHEMA_V22 = """
    ALTER TABLE cards ADD COLUMN learns TEXT NOT NULL DEFAULT '';
    CREATE INDEX cards_learns ON cards(learns) WHERE learns != '';
"""

# Where a request for an evolution was asked from (ADR 0101), a key (`board:<id>`, `agent:<id>`, `card:<n>`, `instance`), fixed at birth; empty for any other card. The cards that make an agent learn were requests from that agent.
SCHEMA_V23 = """
    ALTER TABLE cards ADD COLUMN asked_from TEXT NOT NULL DEFAULT '';
    CREATE INDEX cards_asked_from ON cards(asked_from) WHERE asked_from != '';
    UPDATE cards SET asked_from = 'agent:' || learns WHERE learns != '';
"""

# The card's Director (ADR 0102), a login, fixed at birth; empty: a shared card, which every Director counts. The cards before it are shared.
SCHEMA_V24 = """
    ALTER TABLE cards ADD COLUMN director TEXT NOT NULL DEFAULT '';
"""

# The card's theme (ADR 0111): the subject of the product it moved forward, one short name; empty: none. The cards before it have none.
SCHEMA_V25 = """
    ALTER TABLE cards ADD COLUMN theme TEXT NOT NULL DEFAULT '';
"""

# The card's tuning (ADR 0115): the harness, the model and the effort it asked of its handler's agent, as JSON of the values chosen alone, fixed at creation; empty: nothing chosen.
SCHEMA_V26 = """
    ALTER TABLE cards ADD COLUMN tuning TEXT NOT NULL DEFAULT '';
"""

# The stewards' switches are Board's: `board_post_off` took the rows of `card_off` that were no routine's (the routines' went to `board_routine_off`), so Card's table goes.
SCHEMA_V27 = """
    DROP TABLE card_off;
"""

# The stage stewards' proofs are Board's: `board_told` took the `stage` rows of `card_told`, so Card drops them.
SCHEMA_V28 = """
    DELETE FROM card_told WHERE kind = 'stage';
"""

# The task stewards' proofs and keepers are Board's: `board_told` took the `watch` and `target-*` rows of `card_told`, and `board_watch` the rows of `card_watch`, so Card drops them.
SCHEMA_V29 = """
    DELETE FROM card_told WHERE kind IN ('watch', 'target-cost', 'target-lead', 'target-stay');
    DROP TABLE card_watch;
"""

# The pull request a card takes up (`owner/name#42`), fixed at creation; empty for any other.
SCHEMA_V30 = """
    ALTER TABLE cards ADD COLUMN pull TEXT NOT NULL DEFAULT '';
    CREATE INDEX cards_pull ON cards(pull) WHERE pull != '';
"""

# Who follows whom: `told` is the position of the followed card at the last message, or at the subscription (its state, when it entered it, when it was archived), the proof a message was told.
SCHEMA_V31 = """
    CREATE TABLE card_follow (
      follower INTEGER NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
      followed INTEGER NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
      told TEXT NOT NULL,
      PRIMARY KEY (follower, followed));
    CREATE INDEX card_follow_followed ON card_follow(followed);
"""

# The card's lot: the name of the lot of its board that carries it; empty: none.
SCHEMA_V32 = """
    ALTER TABLE cards ADD COLUMN lot TEXT NOT NULL DEFAULT '';
"""

# The cards that block a card (card 641): `blocker` is waited for by `card`; `by_director`: the Director posed the link, his alone to take off.
SCHEMA_V33 = """
    CREATE TABLE card_block (
      card INTEGER NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
      blocker INTEGER NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
      by_director INTEGER NOT NULL,
      at TEXT NOT NULL,
      PRIMARY KEY (card, blocker));
    CREATE INDEX card_block_blocker ON card_block(blocker);
"""

# The card that chose an issue and armed this one (card 670): the number of a routine's card, 0 for every other card.
SCHEMA_V34 = """
    ALTER TABLE cards ADD COLUMN picked_by INTEGER NOT NULL DEFAULT 0;
    CREATE INDEX cards_picked_by ON cards(picked_by) WHERE picked_by != 0;
"""

_SEARCHED = ("title", "brief")


def _distance(a: str, b: str) -> int:
    """Edit distance between two texts: a letter added, missing, substituted, or two neighbours swapped, is one."""
    rows = [list(range(len(b) + 1))]
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            d = min(rows[i - 1][j] + 1, row[j - 1] + 1, rows[i - 1][j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                d = min(d, rows[i - 2][j - 2] + 1)
            row.append(d)
        rows.append(row)
    return rows[-1][-1]


def _near(folded: str) -> Callable[[str], bool]:
    """Says of a text (folded) whether one of its words is a typo away from `folded`, or from the start of one: 1 typo for 4 to 7
    letters, 2 beyond; 3 or fewer are not asked. A distance is dear and the cards have words by the hundred thousand: a word is weighed
    once, long enough to be near and lacking no more letters of `folded` than its typos may take, one each at most."""
    allowed = 1 if len(folded) <= 7 else 2
    letters = set(folded)
    words = re.compile(rf"\w{{{len(folded) - allowed},}}")

    @cache
    def near(word: str) -> bool:
        if len(letters.difference(word)) > allowed:
            return False
        return _distance(folded, word) <= allowed or _distance(folded, word[: len(folded)]) <= allowed

    return lambda text: any(map(near, words.findall(text)))


def _outside(states: Mapping[str, Sequence[str]], at: bool = False) -> tuple[str, str]:
    """The test that a card is at none of the `states` of its board (by board; `at`: at one of them), and its argument: their pairs of board and state."""
    pairs = json.dumps([[b, s] for b, each in states.items() for s in each])
    # read once into a set, then asked of each card: a subquery on the card's own columns would read every pair again for each card
    ended = "SELECT json_extract(value, '$[0]'), json_extract(value, '$[1]') FROM json_each(?)"
    return f"(board, state) {'' if at else 'NOT '}IN ({ended})", pairs


def _where(
    board: str | Sequence[str],
    state: str | Iterable[str],
    query: str,
    archived: bool | None,
    outside: Sequence[str] | Mapping[str, Sequence[str]] = (),
    ids: Iterable[int] | None = None,
    asked_from: str = "",
    routine: str = "",
    paused: bool = False,
    since: str = "",
) -> tuple[str, list[Any]]:
    terms: list[str] = []
    args: list[Any] = []
    if paused:
        terms.append("id IN (SELECT card_id FROM card_pause)")
    if ids is not None:  # none named is none, not all
        terms.append("id IN (SELECT value FROM json_each(?))")
        args.append(json.dumps(sorted(set(ids))))
    if archived is not None:
        terms.append("archived_at IS NOT NULL" if archived else "archived_at IS NULL")
    if board and not isinstance(board, str):  # several boards: those of a read of every board
        terms.append("board IN (SELECT value FROM json_each(?))")
        args.append(json.dumps(list(board)))
    if not isinstance(state, str):  # several states: none named is none, not all
        terms.append("state IN (SELECT value FROM json_each(?))")
        args.append(json.dumps(sorted(state)))
    for column, value in (("board", board if isinstance(board, str) else ""), ("state", state if isinstance(state, str) else "")):
        if value:
            terms.append(f"{column}=?")
            args.append(value)
    if asked_from:  # `asked_from != ''` is the WHERE of the partial index `cards_asked_from`, word for word
        terms.append("asked_from != '' AND asked_from=?")
        args.append(asked_from)
    if routine:  # `routine != ''` is the WHERE of the partial index `cards_routine(board, routine)`, word for word
        terms.append("routine != '' AND routine=?")
        args.append(routine)
    if isinstance(outside, Mapping):
        if any(outside.values()):
            test, pairs = _outside(outside)
            terms.append(f"({test} OR state_at >= ?)" if since else test)
            args += [pairs, since] if since else [pairs]
    elif outside:
        terms.append(f"state NOT IN ({', '.join('?' * len(outside))})")
        args += outside
    if query:
        matches = [f"instr(card_fold({c}), ?) > 0" for c in _SEARCHED]
        args += [fold(query)] * len(_SEARCHED)
        number = query.removeprefix("#")
        if number.isascii() and number.isdigit():
            matches.append("id=?")
            args.append(int(number))
        terms.append("(" + " OR ".join(matches) + ")")
    return (" WHERE " + " AND ".join(terms)) if terms else "", args


class CardStore:
    def __init__(self, ledger: Ledger):
        self._ledger = ledger
        self._db = ledger.db
        ledger.function("card_fold", 1, fold)

    def in_transaction(self) -> bool:
        return self._db.in_transaction

    def transaction(self) -> AbstractContextManager[None]:
        """One write transaction on the ledger (BEGIN IMMEDIATE): what is read inside is not changed by another process before the
        commit, and everything written is kept whole, or not at all."""
        return self._ledger.transaction()

    def counter(self) -> int:
        """The last number given to a card (0: none yet)."""
        r = self._db.execute("SELECT seq FROM sqlite_sequence WHERE name = 'cards'").fetchone()
        return int(r[0]) if r else 0

    def floor(self, n: int) -> None:
        """The counter of cards held at `n` at least: the next card is numbered above it, never below. Written only when the counter is
        under `n` (a restored ledger remembers fewer cards than the machine holds folders for); a counter above is left as it is."""
        self._db.execute(
            "INSERT INTO sqlite_sequence (name, seq) SELECT 'cards', 0 WHERE NOT EXISTS (SELECT 1 FROM sqlite_sequence WHERE name = 'cards')"
        )
        self._db.execute("UPDATE sqlite_sequence SET seq = ? WHERE name = 'cards' AND seq < ?", (n, n))

    def card(self, id: int) -> CardEntry | None:
        r = self._db.execute("SELECT * FROM cards WHERE id=?", (id,)).fetchone()
        return _card(r) if r else None

    def add_card(self, c: CardEntry) -> CardEntry:
        cur = self._db.execute(
            "INSERT INTO cards (title, brief, board, state, state_at, created_at, updated_at, requester_kind, requester_ref, type, issue, pull, routine, parent, brief_files, learns, asked_from, director, tuning, picked_by)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                c.title,
                c.brief,
                c.board,
                c.state,
                c.state_at,
                c.created_at,
                c.updated_at,
                c.requester.kind,
                c.requester.ref,
                c.type,
                c.issue,
                c.pull,
                c.routine,
                c.parent,
                c.brief_files,
                c.learns,
                c.asked_from,
                c.director,
                c.tuning,
                c.picked_by,
            ),
        )
        return replace(c, id=int(cur.lastrowid or 0))

    def keep_files(self, id: int, names: Sequence[str]) -> None:
        """The names the media keeps the files of a card's brief under, written once, as the card is born (ADR 0080)."""
        self._db.execute("UPDATE cards SET brief_files=? WHERE id=?", ("\n".join(names), id))

    # `parent != 0`, `issue != ''`, `pull != ''` and `learns != ''` in the reads below are the WHERE of the partial indexes `cards_parent`, `cards_issue`, `cards_pull` and `cards_learns`, word for word:
    # without them SQLite cannot know that a bound value is not the one the index leaves out, and scans every card.
    def sub_states(self, parents: Iterable[int]) -> dict[int, list[tuple[int, str, str]]]:
        """Of each of `parents`, its sub-cards not archived, in order, each with its state and its type (a parent with none is left out)."""
        sql = "SELECT parent, id, state, type FROM cards WHERE archived_at IS NULL AND parent != 0 AND parent IN (SELECT value FROM json_each(?)) ORDER BY id"
        found: dict[int, list[tuple[int, str, str]]] = {}
        for r in self._db.execute(sql, (json.dumps(list(parents)),)):
            found.setdefault(int(r[0]), []).append((int(r[1]), str(r[2]), str(r[3])))
        return found

    def blockers_of(self, cards: Iterable[int]) -> dict[int, list[tuple[int, str, bool]]]:
        """Of each of `cards`, the cards that block it, archived ones too, in order, each with its state and whether it is archived (a
        card nothing blocks is left out)."""
        sql = (
            "SELECT b.card, c.id, c.state, c.archived_at IS NOT NULL FROM card_block b JOIN cards c ON c.id = b.blocker"
            " WHERE b.card IN (SELECT value FROM json_each(?)) ORDER BY c.id"
        )
        found: dict[int, list[tuple[int, str, bool]]] = {}
        for r in self._db.execute(sql, (json.dumps(list(cards)),)):
            found.setdefault(int(r[0]), []).append((int(r[1]), str(r[2]), bool(r[3])))
        return found

    def blocked_by(self, blockers: Iterable[int]) -> dict[int, list[tuple[int, str, str]]]:
        """Of each of `blockers`, the cards not archived it blocks, in order, each with its state and its type (a card that blocks none
        is left out)."""
        sql = (
            "SELECT b.blocker, c.id, c.state, c.type FROM card_block b JOIN cards c ON c.id = b.card AND c.archived_at IS NULL"
            " WHERE b.blocker IN (SELECT value FROM json_each(?)) ORDER BY c.id"
        )
        found: dict[int, list[tuple[int, str, str]]] = {}
        for r in self._db.execute(sql, (json.dumps(list(blockers)),)):
            found.setdefault(int(r[0]), []).append((int(r[1]), str(r[2]), str(r[3])))
        return found

    def sub_cards(self, parent: int) -> list[int]:
        """The numbers of the cards born of `parent`'s split, archived ones too, in order."""
        return [int(r[0]) for r in self._db.execute("SELECT id FROM cards WHERE parent != 0 AND parent=? ORDER BY id", (parent,))]

    def children(self, parents: Iterable[int]) -> dict[int, list[int]]:
        """Of each of `parents`, the numbers of the cards born of its split, archived ones too, in order (a card with none is left out)."""
        sql = "SELECT parent, id FROM cards WHERE parent != 0 AND parent IN (SELECT value FROM json_each(?)) ORDER BY id"
        found: dict[int, list[int]] = {}
        for r in self._db.execute(sql, (json.dumps(list(parents)),)):
            found.setdefault(int(r[0]), []).append(int(r[1]))
        return found

    def sub_cards_of(self, boards: Sequence[str]) -> list[CardEntry]:
        """The cards of these boards not archived that are sub-cards, in order."""
        sql = "SELECT * FROM cards WHERE board IN (SELECT value FROM json_each(?)) AND parent<>0 AND archived_at IS NULL ORDER BY id"
        return [_card(r) for r in self._db.execute(sql, (json.dumps(list(boards)),))]

    def heads(self, board: str, *, archived: bool = False) -> list[tuple[int, str, str, str, str, bool]]:
        """The cards of the board not archived (`archived`: the archived ones too), newest first, by what a caller who follows them all
        reads: number, title, state, when it entered it, type, whether archived. Not `listed`: no brief, no card made of a row."""
        sql = f"SELECT id, title, state, state_at, type, archived_at FROM cards WHERE board=?{'' if archived else ' AND archived_at IS NULL'} ORDER BY id DESC"
        return [(int(r[0]), str(r[1]), str(r[2]), str(r[3]), str(r[4]), r[5] is not None) for r in self._db.execute(sql, (board,))]

    def alive(self, board: str, ends: Sequence[str]) -> list[int]:
        """The numbers of the cards of the board neither archived nor at one of `ends`, newest first."""
        where, args = _where(board, "", "", False, ends)
        return [int(r[0]) for r in self._db.execute(f"SELECT id FROM cards{where} ORDER BY id DESC", args)]

    def sub_links(self, board: str) -> set[tuple[int, int]]:
        """The sub-cards of the board not archived, each with its parent card."""
        sql = "SELECT id, parent FROM cards WHERE board=? AND parent != 0 AND archived_at IS NULL"
        return {(int(r[0]), int(r[1])) for r in self._db.execute(sql, (board,))}

    def linked(self, board: str) -> list[int]:
        """The cards of the board not archived that others weigh on: a sub-card not archived, or a card that blocks it."""
        sql = (
            "SELECT p.id FROM cards c JOIN cards p ON p.id = c.parent WHERE c.parent != 0 AND c.archived_at IS NULL AND p.board=?1 AND p.archived_at IS NULL"
            " UNION SELECT c.id FROM card_block b JOIN cards c ON c.id = b.card WHERE c.board=?1 AND c.archived_at IS NULL"
        )
        return [int(r[0]) for r in self._db.execute(sql, (board,))]

    def set_parent(self, id: int, parent: int, at: str) -> None:
        self._db.execute("UPDATE cards SET parent=?, updated_at=? WHERE id=?", (parent, at, id))

    def set_state(self, id: int, state: str, at: str) -> None:
        self._db.execute("UPDATE cards SET state=?, state_at=?, updated_at=? WHERE id=?", (state, at, at, id))

    def set_type(self, id: int, type: str, at: str) -> None:
        self._db.execute("UPDATE cards SET type=?, updated_at=? WHERE id=?", (type, at, id))

    def set_theme(self, id: int, theme: str, at: str) -> None:
        self._db.execute("UPDATE cards SET theme=?, updated_at=? WHERE id=?", (theme, at, id))

    def themes(self, board: str) -> list[str]:
        """The themes the cards of the board carry, archived ones included, each once, in a stable order."""
        sql = "SELECT DISTINCT theme FROM cards WHERE board=? AND theme<>'' ORDER BY theme"
        return [r[0] for r in self._db.execute(sql, (board,))]

    def set_lot(self, id: int, lot: str, at: str) -> None:
        self._db.execute("UPDATE cards SET lot=?, updated_at=? WHERE id=?", (lot, at, id))

    def relot(self, board: str, was: str, to: str) -> int:
        """Every card of the board that carries the lot `was`, archived ones too, carries `to`: how many. `updated_at` does not move."""
        return self._db.execute("UPDATE cards SET lot=? WHERE board=? AND lot=?", (to, board, was)).rowcount

    def in_lot(self, board: str, lot: str) -> list[int]:
        """The numbers of the cards not archived of the board that carry the lot, spelled as `cards.lot` keeps it."""
        sql = "SELECT id FROM cards WHERE board=? AND lot=? AND archived_at IS NULL ORDER BY id DESC"
        return [r[0] for r in self._db.execute(sql, (board, lot))]

    def lotted(self, board: str) -> dict[str, int]:
        """How many cards of the board each lot carries, by the lot's name, archived cards included."""
        sql = "SELECT lot, COUNT(*) FROM cards WHERE board=? AND lot<>'' GROUP BY lot"
        return {r[0]: r[1] for r in self._db.execute(sql, (board,))}

    def set_title(self, id: int, title: str, at: str) -> None:
        self._db.execute("UPDATE cards SET title=?, updated_at=? WHERE id=?", (title, at, id))

    def archive(self, id: int, archived_at: str | None, at: str) -> None:
        """The card archived at `archived_at`, or no longer archived (None)."""
        self._db.execute("UPDATE cards SET archived_at=?, updated_at=? WHERE id=?", (archived_at, at, id))

    def listed(
        self,
        *,
        board: str | Sequence[str] = "",
        state: str | Iterable[str] = "",
        query: str = "",
        archived: bool | None = False,
        outside: Sequence[str] | Mapping[str, Sequence[str]] = (),
        ids: Iterable[int] | None = None,
        asked_from: str = "",
        routine: str = "",
        paused: bool = False,
        limit: int = 0,
        offset: int = 0,
        by: Literal["newest", "entered"] = "newest",
        since: str = "",
    ) -> list[CardEntry]:
        """The cards, newest first; `archived` False (the default) or True keeps only the cards not archived or the archived ones, None
        all of them; `state`, one or several (none named: no card); `outside`, the states to leave out, but for the cards that entered one
        of them `since` (by board); `ids`, only these numbers (None: any); `paused`, only those put aside; `by` "entered", the last entry into
        the state first, the cards with no date last, the highest number first among equals (`Sort.key`'s order, within one group)."""
        where, args = _where(board, state, query, archived, outside, ids, asked_from, routine, paused, since)
        page = " LIMIT ? OFFSET ?" if limit or offset else ""
        args += [limit or -1, offset] if page else []
        order = "state_at = '', state_at DESC, id DESC" if by == "entered" else "id DESC"
        return [_card(r) for r in self._db.execute(f"SELECT * FROM cards{where} ORDER BY {order}{page}", args)]

    def search(self, text: str, limit: int) -> list[CardEntry]:
        """The cards that match `text` (its number, its title, its brief), the archived ones too, in one query: the exact number first,
        then the cards not archived before the archived, the title that starts with the text before the title that has it inside before
        the brief, then the latest modified; then, room left, the cards a small typo away (`_near`), in the same order. No text: the cards not archived, the latest modified."""
        where, args = _where("", "", text, None if text else False)
        number = text.removeprefix("#")
        exact = int(number) if number.isascii() and number.isdigit() else 0
        folded = fold(text)
        order = (
            "(id=?) DESC, archived_at IS NOT NULL, instr(card_fold(title), ?) = 1 DESC, instr(card_fold(title), ?) > 0 DESC,"
            " updated_at DESC, id DESC"
        )
        sql = f"SELECT * FROM cards{where} ORDER BY {order} LIMIT ?"
        found = [_card(r) for r in self._db.execute(sql, [*args, exact, folded, folded, limit])]
        # the exact ones first, then those a small typo away: not archived first, the latest modified
        if text and len(found) < limit and len(folded) > 3:
            seen, near = {c.id for c in found}, _near(folded)
            rows = self._db.execute("SELECT * FROM cards ORDER BY archived_at IS NOT NULL, updated_at DESC, id DESC")
            others = (r for r in rows if r["id"] not in seen and any(near(fold(r[c])) for c in _SEARCHED))
            found += [_card(r) for r in islice(others, limit - len(found))]
        return found

    def boards(self) -> list[str]:
        """The boards that have cards not archived, by id."""
        sql = "SELECT DISTINCT board FROM cards WHERE board<>'' AND archived_at IS NULL ORDER BY board"
        return [str(r[0]) for r in self._db.execute(sql)]

    def states(self, board: str) -> list[str]:
        """The states the cards of the board are at, archived ones too: read in the index alone."""
        return [str(r[0]) for r in self._db.execute("SELECT DISTINCT state FROM cards WHERE board=? ORDER BY state", (board,))]

    def counts(self) -> list[tuple[str, str, int]]:
        """How many cards not archived each board has at each state, as (board, state, count)."""
        sql = "SELECT board, state, COUNT(*) FROM cards WHERE board<>'' AND archived_at IS NULL GROUP BY board, state ORDER BY board, state"
        return [(str(r[0]), str(r[1]), int(r[2])) for r in self._db.execute(sql)]

    def counted_by_lot(self, *, board: str = "", state: str = "", query: str = "", ids: Iterable[int] | None = None) -> dict[str, int]:
        """The cards `counted` counts (not archived), by lot (`""`: none)."""
        where, args = _where(board, state, query, False, ids=ids)
        return {lot: int(n) for lot, n in self._db.execute(f"SELECT lot, COUNT(*) FROM cards{where} GROUP BY lot", args)}

    def counted(
        self,
        *,
        board: str = "",
        state: str = "",
        query: str = "",
        archived: bool | None = False,
        ids: Iterable[int] | None = None,
        asked_from: str = "",
        routine: str = "",
    ) -> int:
        where, args = _where(board, state, query, archived, ids=ids, asked_from=asked_from, routine=routine)
        return int(self._db.execute(f"SELECT COUNT(*) FROM cards{where}", args).fetchone()[0])

    def delivered_since(self, states: Mapping[str, Sequence[str]], since: str) -> dict[str, int]:
        """Of each board of `states` (the states that count as delivered), the cards, archived or not, that reached one of them at or after
        `since` (a UTC stamp), in one read. A board with none is left out."""
        test, pairs = _outside(states, at=True)
        sql = (
            f"SELECT board, COUNT(*) FROM cards WHERE state_at >= ? AND board IN (SELECT value FROM json_each(?)) AND {test} GROUP BY board"
        )
        return {str(r[0]): int(r[1]) for r in self._db.execute(sql, (since, json.dumps(list(states)), pairs))}

    def tally(self, ended: Mapping[str, Sequence[str]]) -> dict[str, tuple[int, dict[str, int]]]:
        """Of each board of `ended` (its end states), how many cards not archived it has, and by lot how many of them are at none of its end
        states, in one read. A board with no card is left out, and so is a lot with none of those."""
        test, pairs = _outside(ended)
        sql = f"SELECT board, lot, COUNT(*), SUM({test}) FROM cards WHERE archived_at IS NULL AND board IN (SELECT value FROM json_each(?)) GROUP BY board, lot"
        found: dict[str, tuple[int, dict[str, int]]] = {}
        for r in self._db.execute(sql, (pairs, json.dumps(list(ended)))):
            total, open_by_lot = found.get(str(r[0]), (0, {}))
            if int(r[3]):
                open_by_lot[str(r[1])] = int(r[3])
            found[str(r[0])] = (total + int(r[2]), open_by_lot)
        return found

    def armed(self, refs: Iterable[str], by: Literal["issue", "pull"] = "issue") -> dict[str, int]:
        """The cards not archived armed from these issues (or pull requests, `by="pull"`): a reference -> its card (the first, if ever there were two)."""
        refs = list(refs)
        found: dict[str, int] = {}
        if refs:
            marks = ",".join("?" * len(refs))
            sql = f"SELECT {by}, id FROM cards WHERE archived_at IS NULL AND {by} != '' AND {by} IN ({marks}) ORDER BY id"
            for r in self._db.execute(sql, refs):
                found.setdefault(r[by], r["id"])
        return found

    def last_pull_type(self, board: str) -> str:
        """The type of the newest card of `board` armed from a pull request, archived ones too; empty when there is none."""
        row = self._db.execute("SELECT type FROM cards WHERE board=? AND pull != '' ORDER BY id DESC LIMIT 1", (board,)).fetchone()
        return str(row["type"]) if row else ""

    def issued(self, issues: Iterable[str]) -> dict[str, int]:
        """The card of each of these issues, archived ones too, a card not archived first (the first of those, if ever there were two)."""
        refs = list(issues)
        found: dict[str, int] = {}
        if refs:
            marks = ",".join("?" * len(refs))
            sql = f"SELECT issue, id FROM cards WHERE issue != '' AND issue IN ({marks}) ORDER BY archived_at IS NOT NULL, id"
            for r in self._db.execute(sql, refs):
                found.setdefault(r["issue"], r["id"])
        return found

    def picked(self, chooser: int) -> int:
        """The card `chooser` armed, archived or not; 0: none (`picked_by != 0` is the WHERE of the partial index `cards_picked_by`)."""
        row = self._db.execute("SELECT id FROM cards WHERE picked_by != 0 AND picked_by=?", (chooser,)).fetchone()
        return int(row["id"]) if row else 0

    def learning(self, agent: str) -> list[CardEntry]:
        """The cards not archived that make `agent` learn, in order (`learns != ''` is the WHERE of the partial index `cards_learns`)."""
        sql = "SELECT * FROM cards WHERE archived_at IS NULL AND learns != '' AND learns=? ORDER BY id"
        return [_card(r) for r in self._db.execute(sql, (agent,))]

    def last_routines(self, board: str) -> dict[str, CardEntry]:
        """The newest card each routine of the board opened, archived ones too: a routine's id -> its card. A card a routine's card
        armed carries the routine too and is not one of them (`picked_by`)."""
        sql = (
            "SELECT * FROM cards WHERE id IN (SELECT MAX(id) FROM cards WHERE board=? AND routine != '' AND picked_by = 0 GROUP BY routine)"
        )
        return {r["routine"]: _card(r) for r in self._db.execute(sql, (board,))}

    def told(self, kind: str, cards: Iterable[int]) -> dict[int, tuple[str, ...]]:
        """Of `cards`, those told what `kind` says: the entry (its key's parts) they were told it at."""
        sql = "SELECT card_id, key FROM card_told WHERE kind = ? AND card_id IN (SELECT value FROM json_each(?))"
        return {int(r[0]): tuple(json.loads(r[1])) for r in self._db.execute(sql, (kind, json.dumps(list(cards))))}

    def told_on(self, kind: str, board: str) -> dict[int, tuple[str, ...]]:
        """`told`, of the cards of the board not archived."""
        sql = "SELECT t.card_id, t.key FROM card_told t JOIN cards c ON c.id = t.card_id WHERE t.kind=? AND c.board=? AND c.archived_at IS NULL"
        return {int(r[0]): tuple(json.loads(r[1])) for r in self._db.execute(sql, (kind, board))}

    def set_told(self, card: int, kind: str, key: tuple[str, ...] | None) -> None:
        """The card marked told what `kind` says at `key`, or, None, no more (a card told its turn is no more told it waits). A `follow`
        proof is the subscription's own: its key is the followed card and its position, and a subscription gone is not brought back."""
        if kind == "follow":
            assert key is not None
            self._db.execute(
                "UPDATE card_follow SET told=? WHERE follower=? AND followed=?", (json.dumps(list(key[1:])), card, int(key[0]))
            )
        elif key is None:
            self._db.execute("DELETE FROM card_told WHERE card_id=? AND kind=?", (card, kind))
        else:
            self._db.execute(
                "INSERT INTO card_told (card_id, kind, key) VALUES (?, ?, ?) ON CONFLICT(card_id, kind) DO UPDATE SET key=excluded.key",
                (card, kind, json.dumps(list(key))),
            )

    def follow(self, follower: int, followed: int, told: tuple[str, str, str]) -> bool:
        """The card subscribed to another, told up to `told`; False: it already was."""
        sql = "INSERT INTO card_follow (follower, followed, told) VALUES (?, ?, ?) ON CONFLICT DO NOTHING"
        return self._db.execute(sql, (follower, followed, json.dumps(list(told)))).rowcount > 0

    def unfollow(self, follower: int, followed: int) -> bool:
        """The subscription ended; False: there was none."""
        return self._db.execute("DELETE FROM card_follow WHERE follower=? AND followed=?", (follower, followed)).rowcount > 0

    def follows(self, card: int) -> tuple[list[int], list[int]]:
        """The cards `card` follows, and those that follow it, by number."""
        mine = self._db.execute("SELECT followed FROM card_follow WHERE follower=? ORDER BY followed", (card,))
        theirs = self._db.execute("SELECT follower FROM card_follow WHERE followed=? ORDER BY follower", (card,))
        return [int(r[0]) for r in mine], [int(r[0]) for r in theirs]

    def following(self, cards: Iterable[int]) -> dict[int, list[CardEntry]]:
        """The cards each of `cards` follows, by follower; one that follows none is left out. One join."""
        sql = (
            "SELECT f.follower, c.* FROM card_follow f JOIN cards c ON c.id = f.followed"
            " WHERE f.follower IN (SELECT value FROM json_each(?))"
        )
        found: dict[int, list[CardEntry]] = {}
        for r in self._db.execute(sql, (json.dumps(list(cards)),)):
            found.setdefault(int(r["follower"]), []).append(_card(r))
        return found

    def followers(self, of: Iterable[int] | None = None) -> list[tuple[CardEntry, CardEntry, tuple[str, str, str]]]:
        """Each subscription (those to the cards `of`, all when None) as (follower, followed, told), by follower then followed: one join."""
        sql = (
            "SELECT f.told, a.*, b.id AS b_id FROM card_follow f JOIN cards a ON a.id = f.follower JOIN cards b ON b.id = f.followed"
            " WHERE (?1 IS NULL OR f.followed IN (SELECT value FROM json_each(?1))) ORDER BY f.follower, f.followed"
        )
        rows = self._db.execute(sql, (None if of is None else json.dumps(list(of)),)).fetchall()
        followed = self.cards(r["b_id"] for r in rows)
        return [(_card(r), followed[r["b_id"]], _position(r["told"])) for r in rows]

    def block(self, card: int, blocker: int, by_director: bool, at: str) -> str:
        """The link posed (`posed`), or an agent's made the Director's (`taken`); empty: nothing to change."""
        sql = "INSERT INTO card_block (card, blocker, by_director, at) VALUES (?, ?, ?, ?) ON CONFLICT DO NOTHING"
        if self._db.execute(sql, (card, blocker, by_director, at)).rowcount > 0:
            return "posed"
        sql = "UPDATE card_block SET by_director=1 WHERE card=? AND blocker=? AND ? AND NOT by_director"
        return "taken" if self._db.execute(sql, (card, blocker, by_director)).rowcount > 0 else ""

    def unblock(self, card: int, blocker: int) -> bool:
        """The link taken off; False: there was none."""
        return self._db.execute("DELETE FROM card_block WHERE card=? AND blocker=?", (card, blocker)).rowcount > 0

    def directors_block(self, card: int, blocker: int) -> bool:
        """Whether the link is there and the Director posed it."""
        sql = "SELECT 1 FROM card_block WHERE card=? AND blocker=? AND by_director"
        return self._db.execute(sql, (card, blocker)).fetchone() is not None

    def links(self, card: int) -> tuple[list[tuple[CardEntry, bool]], list[tuple[CardEntry, bool]]]:
        """The cards that block `card`, and those it blocks, by number, each with whether the Director posed the link."""
        ends = []
        for near, far in (("card", "blocker"), ("blocker", "card")):
            sql = f"SELECT c.*, b.by_director FROM card_block b JOIN cards c ON c.id = b.{far} WHERE b.{near}=? ORDER BY c.id"
            ends.append([(_card(r), bool(r["by_director"])) for r in self._db.execute(sql, (card,))])
        return ends[0], ends[1]

    def waits_on(self, card: int, other: int) -> bool:
        """Whether `card` waits on `other`, directly or through others: a card waits on those that block it, a parent card on its
        sub-cards. `card` waits on itself."""
        sql = (
            "WITH RECURSIVE waited(id) AS (SELECT ?1 UNION SELECT e.blocker FROM waited w JOIN"
            " (SELECT card, blocker FROM card_block UNION ALL SELECT parent, id FROM cards WHERE parent != 0) e ON e.card = w.id)"
            " SELECT 1 FROM waited WHERE id = ?2"
        )
        return self._db.execute(sql, (card, other)).fetchone() is not None

    def paused(self, cards: Iterable[int]) -> dict[int, tuple[str, str]]:
        """Of `cards`, those put aside by the Director: since when, and why."""
        sql = "SELECT card_id, since, reason FROM card_pause WHERE card_id IN (SELECT value FROM json_each(?))"
        return {int(r[0]): (r[1], r[2]) for r in self._db.execute(sql, (json.dumps(list(cards)),))}

    def set_pause(self, card: int, since: str, reason: str) -> None:
        """The card put aside `since`, for `reason`, with nothing held for its handler yet."""
        self._db.execute("INSERT INTO card_pause (card_id, since, reason) VALUES (?, ?, ?)", (card, since, reason))

    def hold(self, card: int, text: str) -> bool:
        """`text` kept for the card's handler, told when the card resumes; False: the card is not in pause."""
        row = self._db.execute("SELECT held FROM card_pause WHERE card_id = ?", (card,)).fetchone()
        if row is None:
            return False
        held = [*json.loads(row[0]), text]
        self._db.execute("UPDATE card_pause SET held = ? WHERE card_id = ?", (json.dumps(held), card))
        return True

    def clear_pause(self, card: int) -> list[str]:
        """The card back at work: what was held for its handler, in order (none when it was not in pause)."""
        row = self._db.execute("SELECT held FROM card_pause WHERE card_id = ?", (card,)).fetchone()
        self._db.execute("DELETE FROM card_pause WHERE card_id = ?", (card,))
        return [str(x) for x in json.loads(row[0])] if row else []

    def purge(self, board: str) -> list[int]:
        """Every card of the board removed, archived ones too, with what Card kept of each (told, watched, put aside): the numbers of the cards. Their journals and deposits are their modules', purged by the caller."""
        gone = [int(r[0]) for r in self._db.execute("SELECT id FROM cards WHERE board=?", (board,))]
        ids = json.dumps(gone)
        for table in ("card_told", "card_pause"):
            self._db.execute(f"DELETE FROM {table} WHERE card_id IN (SELECT value FROM json_each(?))", (ids,))
        self._db.execute(
            "DELETE FROM card_follow WHERE follower IN (SELECT value FROM json_each(?)) OR followed IN (SELECT value FROM json_each(?))",
            (ids, ids),
        )
        self._db.execute(
            "DELETE FROM card_block WHERE card IN (SELECT value FROM json_each(?)) OR blocker IN (SELECT value FROM json_each(?))",
            (ids, ids),
        )
        self._db.execute("DELETE FROM cards WHERE board=?", (board,))
        return gone

    def cards(self, ids: Iterable[int]) -> dict[int, CardEntry]:
        """These cards, by number (those that do not exist are left out)."""
        rows = self._db.execute("SELECT * FROM cards WHERE id IN (SELECT value FROM json_each(?))", (json.dumps(sorted(set(ids))),))
        return {r["id"]: _card(r) for r in rows}

    def known(self, ids: Iterable[int]) -> dict[int, tuple[str, str, str, bool]]:
        """Of these cards, those that exist: their title, board and state, and whether the Director put them aside; one query."""
        sql = (
            "SELECT id, title, board, state, EXISTS (SELECT 1 FROM card_pause WHERE card_id = cards.id) FROM cards"
            " WHERE id IN (SELECT value FROM json_each(?))"
        )
        return {r[0]: (r[1], r[2], r[3], bool(r[4])) for r in self._db.execute(sql, (json.dumps(sorted(set(ids))),))}


def _position(text: str) -> tuple[str, str, str]:
    state, at, archived = json.loads(text)
    return state, at, archived


def _card(r: sqlite3.Row) -> CardEntry:
    return CardEntry(
        id=r["id"],
        title=r["title"],
        brief=r["brief"],
        board=r["board"],
        state=r["state"],
        state_at=r["state_at"],
        created_at=r["created_at"],
        updated_at=r["updated_at"],
        requester=Caller(r["requester_kind"], r["requester_ref"]),
        archived_at=r["archived_at"],
        type=r["type"],
        issue=r["issue"],
        pull=r["pull"],
        routine=r["routine"],
        parent=r["parent"],
        brief_files=r["brief_files"],
        learns=r["learns"],
        asked_from=r["asked_from"],
        director=r["director"],
        theme=r["theme"],
        tuning=r["tuning"],
        picked_by=r["picked_by"],
        lot=r["lot"],
    )
