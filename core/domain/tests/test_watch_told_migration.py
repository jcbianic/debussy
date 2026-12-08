"""The task stewards' proofs are Board's (card 410, T3): the migration takes over the `watch` and `target-*` rows Card kept in `card_told`, with the
board of each card, into `board_told`, and `card_watch` (who keeps which card) into `board_watch`; Card drops them. What was told, judged and kept
stays as it was; the proofs of Card's own (`line`, `wake`, `children`) stay."""

import pytest

from debussy import card as card_brick
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS

BEFORE = MIGRATIONS[: MIGRATIONS.index(card_brick.SCHEMA_V28) + 1]  # the ledger as it was, Card still keeping the task stewards' proofs


@pytest.mark.proves("410:C5")
def test_the_watch_and_target_proofs_and_the_keepers_pass_to_board_and_card_keeps_the_others(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, BEFORE, migrate=True)
    for n, board in ((1, "b"), (2, "c")):
        old.db.execute(
            "INSERT INTO cards (id, board, title, state, state_at, created_at, updated_at, requester_kind) VALUES (?, ?, 't', 'build', 'x', 'x', 'x', 'director')",
            (n, board),
        )
    old.db.executemany(
        "INSERT INTO card_told (card_id, kind, key) VALUES (?, ?, ?)",
        (
            (1, "watch", '["x", "1", "y"]'),
            (2, "target-cost", '["work"]'),
            (2, "target-stay", '["build", "x"]'),
            (1, "target-lead", '["work"]'),
            (1, "wake", '["build", "x"]'),
            (1, "line", '["build", "x"]'),
        ),
    )
    old.db.executemany("INSERT INTO card_watch (card_id, watcher) VALUES (?, ?)", ((1, "task-b-1"), (2, "task-c-1")))
    old.db.commit()
    old.db.close()
    ledger = Ledger(path, MIGRATIONS, migrate=True)
    assert [tuple(r) for r in ledger.db.execute("SELECT board, card_id, kind, key FROM board_told ORDER BY card_id, kind")] == [
        ("b", 1, "target-lead", '["work"]'),
        ("b", 1, "watch", '["x", "1", "y"]'),
        ("c", 2, "target-cost", '["work"]'),
        ("c", 2, "target-stay", '["build", "x"]'),
    ]
    assert [tuple(r) for r in ledger.db.execute("SELECT board, card_id, watcher FROM board_watch ORDER BY card_id")] == [
        ("b", 1, "task-b-1"),
        ("c", 2, "task-c-1"),
    ]
    assert [tuple(r) for r in ledger.db.execute("SELECT card_id, kind FROM card_told ORDER BY kind")] == [(1, "line"), (1, "wake")]
    assert not ledger.db.execute("SELECT 1 FROM sqlite_master WHERE name = 'card_watch'").fetchone()
