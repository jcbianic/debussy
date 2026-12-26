"""schema: Debussy's one ledger, `runtime/debussy.sqlite`. Every brick's tables live in it, so a card can reference its session and
its board, a read can join them, and one transaction can span them.

Its history is `MIGRATIONS`, in order, across bricks: each entry is one brick's change, whose SQL the brick exports from its package
(`debussy.session.SCHEMA_V1`, `SCHEMA_V2`…). A schema change is a new constant in the brick and a new entry at the END of this tuple, never an edit
of an old one (its fingerprint is in `core/domain/tests/schema.lock`, and a new one adds its line there); the file's `user_version` counts the entries applied (`kernel.sqlite.Ledger`).

Each table belongs to one brick (or to a module: the runtime's, the instance's mode on this machine; Artefact's, its artifacts; Journal's, the journals), and only its store writes it. Another brick may reference it (a foreign key on its id) and
read it in a join; it changes it only through the owner's interface."""

from __future__ import annotations

from pathlib import Path

from debussy import account, agent, artifact, board, card, host, ids, journal, plan, queue, runners, runtime, session
from debussy.kernel.sqlite import Ledger

# The lanes were removed, and with them the four entries that made their tables. Those entries are history: a file migrated past them never sees them again, so they stay here, word for word, in their place in `MIGRATIONS`, and `LANES_DROPPED` is the entry that ends them.
_LANES_V1 = """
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
_LANES_V2 = "ALTER TABLE lanes ADD COLUMN archived_at TEXT;"
_LANES_V3 = """
    CREATE TABLE lane_cards (
      lane_id TEXT NOT NULL REFERENCES lanes(id) ON DELETE CASCADE, card INTEGER NOT NULL, seen TEXT NOT NULL DEFAULT '',
      PRIMARY KEY (lane_id, card));
    CREATE INDEX lane_cards_card ON lane_cards(card);
"""
_LANES_V4 = """
    ALTER TABLE lanes ADD COLUMN seen TEXT NOT NULL DEFAULT '';
    UPDATE lanes SET seen = CASE WHEN archived_at IS NULL THEN state ELSE '@archived' END;
"""
LANES_DROPPED = """
    DROP TABLE lane_cards;
    DROP TABLE lane_journal;
    DROP TABLE lanes;
"""

# The ids the system emitted take the place of the boards' and the agents' (ADR 0076, H7 and H8; ADR 0062 amended: a migration may change the key of a line's owner, never its content). `ids.SCHEMA_V2` drew them into `id_rekey`; this entry reads that correspondence and rewrites every column that cites one. The journal's two triggers go and come back identical, so that the lines keep their places and their sequence. The history stays word for word. `card_watch` is emptied: the task stewards are born again at the next stop.
REKEYED = """
    UPDATE boards SET id = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = boards.id) WHERE id IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE board_capacity SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = board_capacity.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE board_clones SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = board_clones.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE board_issue_groups SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = board_issue_groups.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE board_pause SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = board_pause.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE board_preset SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = board_preset.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE board_queue_share SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = board_queue_share.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE board_repository_clones SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = board_repository_clones.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE board_state_capacity SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = board_state_capacity.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE board_state_pause SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = board_state_pause.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE card_off SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = card_off.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE cards SET board = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = cards.board) WHERE board IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE jobs SET group_key = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = jobs.group_key) WHERE group_key IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE sessions SET owner_ref = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = sessions.owner_ref) WHERE owner_kind = 'board' AND owner_ref IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE assignments SET owner_ref = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = assignments.owner_ref) WHERE owner_kind = 'board' AND owner_ref IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE artifacts SET owner_ref = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = artifacts.owner_ref) WHERE owner_kind = 'board' AND owner_ref IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE assignments SET owner_ref = (SELECT new FROM id_rekey WHERE kind = 'agent' AND old = assignments.owner_ref) WHERE owner_kind = 'agent' AND owner_ref IN (SELECT old FROM id_rekey WHERE kind = 'agent');
    UPDATE assignments SET role = (SELECT new FROM id_rekey WHERE kind = 'agent' AND old = assignments.role) WHERE role IN (SELECT old FROM id_rekey WHERE kind = 'agent');
    UPDATE sessions SET role = (SELECT new FROM id_rekey WHERE kind = 'agent' AND old = sessions.role) WHERE role IN (SELECT old FROM id_rekey WHERE kind = 'agent');
    UPDATE agent_proposals SET agent = (SELECT new FROM id_rekey WHERE kind = 'agent' AND old = agent_proposals.agent) WHERE agent IN (SELECT old FROM id_rekey WHERE kind = 'agent');
    UPDATE assignments SET thread = 'about:' || (SELECT new FROM id_rekey WHERE kind = 'agent' AND old = substr(assignments.thread, 7))
      WHERE thread LIKE 'about:%' AND substr(thread, 7) IN (SELECT old FROM id_rekey WHERE kind = 'agent');
    DELETE FROM card_watch;
    DROP TRIGGER journal_never_rewritten;
    DROP TRIGGER journal_never_removed;
    UPDATE journal SET owner_ref = (SELECT new FROM id_rekey WHERE kind = 'board' AND old = journal.owner_ref) WHERE owner_kind = 'board' AND owner_ref IN (SELECT old FROM id_rekey WHERE kind = 'board');
    UPDATE journal SET owner_ref = (SELECT new FROM id_rekey WHERE kind = 'agent' AND old = journal.owner_ref) WHERE owner_kind = 'agent' AND owner_ref IN (SELECT old FROM id_rekey WHERE kind = 'agent');
    CREATE TRIGGER journal_never_rewritten BEFORE UPDATE ON journal
      BEGIN SELECT RAISE(ABORT, 'a line of a journal is never rewritten'); END;
    CREATE TRIGGER journal_never_removed BEFORE DELETE ON journal
      WHEN NOT EXISTS (SELECT 1 FROM journal_purged WHERE owner_kind = OLD.owner_kind AND owner_ref = OLD.owner_ref)
      BEGIN SELECT RAISE(ABORT, 'a line of a journal is never removed'); END;
"""

MIGRATIONS: tuple[str, ...] = (
    session.SCHEMA_V1,
    session.SCHEMA_V2,
    card.SCHEMA_V1,
    session.SCHEMA_V3,
    board.SCHEMA_V1,
    card.SCHEMA_V2,
    board.SCHEMA_V2,
    host.SCHEMA_V1,
    session.SCHEMA_V4,
    card.SCHEMA_V3,
    account.SCHEMA_V1,
    card.SCHEMA_V4,
    account.SCHEMA_V2,
    card.SCHEMA_V5,
    card.SCHEMA_V6,
    agent.SCHEMA_V1,
    card.SCHEMA_V7,
    board.SCHEMA_V3,
    runtime.SCHEMA_V1,
    board.SCHEMA_V4,
    session.SCHEMA_V5,
    agent.SCHEMA_V2,
    board.SCHEMA_V5,
    board.SCHEMA_V6,
    card.SCHEMA_V8,
    board.SCHEMA_V7,
    account.SCHEMA_V3,
    card.SCHEMA_V9,
    board.SCHEMA_V8,
    card.SCHEMA_V10,
    _LANES_V1,
    session.SCHEMA_V6,
    agent.SCHEMA_V3,
    _LANES_V2,
    session.SCHEMA_V7,
    agent.SCHEMA_V4,
    _LANES_V3,
    agent.SCHEMA_V5,
    agent.SCHEMA_V6,
    agent.SCHEMA_V7,
    agent.SCHEMA_V8,
    board.SCHEMA_V9,
    card.SCHEMA_V11,
    session.SCHEMA_V8,
    session.SCHEMA_V9,
    _LANES_V4,
    queue.SCHEMA_V1,
    queue.SCHEMA_V2,
    board.SCHEMA_V10,
    queue.SCHEMA_V3,
    queue.SCHEMA_V4,
    session.SCHEMA_V10,
    board.SCHEMA_V11,
    board.SCHEMA_V12,
    board.SCHEMA_V13,
    card.SCHEMA_V12,
    artifact.SCHEMA_V1,
    card.SCHEMA_V13,
    session.SCHEMA_V11,
    journal.SCHEMA_V1,
    card.SCHEMA_V14,
    board.SCHEMA_V14,
    card.SCHEMA_V15,
    card.SCHEMA_V16,
    journal.SCHEMA_V2,
    LANES_DROPPED,
    session.SCHEMA_V12,
    card.SCHEMA_V17,
    queue.SCHEMA_V5,
    queue.SCHEMA_V6,
    session.SCHEMA_V13,
    card.SCHEMA_V18,
    card.SCHEMA_V19,
    queue.SCHEMA_V7,
    card.SCHEMA_V20,  # the card's orchestrator is its handler: the role `card-orchestrator` becomes `card-handler` (ADR 0073)
    board.SCHEMA_V15,
    runtime.SCHEMA_V2,
    session.SCHEMA_V14,
    agent.SCHEMA_V9,
    ids.SCHEMA_V1,
    ids.SCHEMA_V2,
    REKEYED,
    agent.SCHEMA_V10,
    queue.SCHEMA_V8,
    session.SCHEMA_V15,
    queue.SCHEMA_V9,
    card.SCHEMA_V21,
    queue.SCHEMA_V10,
    queue.SCHEMA_V11,
    session.SCHEMA_V16,
    host.SCHEMA_V2,
    account.SCHEMA_V4,
    session.SCHEMA_V17,
    agent.SCHEMA_V11,
    session.SCHEMA_V18,
    session.SCHEMA_V19,
    queue.SCHEMA_V12,
    journal.SCHEMA_V3,
    agent.SCHEMA_V12,
    card.SCHEMA_V22,
    agent.SCHEMA_V13,
    session.SCHEMA_V20,
    runtime.SCHEMA_V3,
    agent.SCHEMA_V14,
    session.SCHEMA_V21,
    card.SCHEMA_V23,
    session.SCHEMA_V22,
    session.SCHEMA_V23,
    card.SCHEMA_V24,
    runners.SCHEMA_V1,
    session.SCHEMA_V24,
    board.SCHEMA_V16,
    session.SCHEMA_V25,
    card.SCHEMA_V25,
    board.SCHEMA_V17,
    plan.SCHEMA_V1,
    plan.SCHEMA_V2,
    plan.SCHEMA_V3,
    account.SCHEMA_V5,
    runners.SCHEMA_V2,
    agent.SCHEMA_V15,
    session.SCHEMA_V26,
    card.SCHEMA_V26,
    board.SCHEMA_V18,
    card.SCHEMA_V27,
    board.SCHEMA_V19,
    card.SCHEMA_V28,
    board.SCHEMA_V20,
    card.SCHEMA_V29,
    plan.SCHEMA_V4,
    card.SCHEMA_V30,
    board.SCHEMA_V21,
    session.SCHEMA_V27,
    account.SCHEMA_V6,
    card.SCHEMA_V31,
    board.SCHEMA_V22,
    card.SCHEMA_V32,
    board.SCHEMA_V23,
    card.SCHEMA_V33,
    board.SCHEMA_V24,
    session.SCHEMA_V28,
    session.SCHEMA_V29,
    board.SCHEMA_V25,
    card.SCHEMA_V34,
    session.SCHEMA_V30,
    agent.SCHEMA_V16,
    account.SCHEMA_V7,
    session.SCHEMA_V31,
)


def open_ledger(path: Path | str, *, migrate: bool = False) -> Ledger:
    """The ledger at `path`: created at `MIGRATIONS` if new, refused if behind them unless `migrate` (only `build.init_ledger`, which
    `debussy start` calls while the instance is down). `:memory:` is a private one, for a test."""
    return Ledger(path, MIGRATIONS, migrate=migrate)
