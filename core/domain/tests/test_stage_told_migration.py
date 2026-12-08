"""The stage stewards' proofs are Board's (card 410, T2): the migration takes over the `stage` rows Card kept in `card_told`, with the board of
each card, into `board_told`, and Card drops them. What was told to a stage steward is still told, for the same entry; the other proofs stay."""

import pytest

from debussy import card as card_brick
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS

BEFORE = MIGRATIONS[: MIGRATIONS.index(card_brick.SCHEMA_V27) + 1]  # the ledger as it was, Card still keeping the stage proofs


@pytest.mark.proves("410:C5")
def test_the_stage_proofs_pass_to_board_with_their_board_and_card_keeps_the_others(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, BEFORE, migrate=True)
    for n, board in ((1, "b"), (2, "c")):
        old.db.execute(
            "INSERT INTO cards (id, board, title, state, state_at, created_at, updated_at, requester_kind) VALUES (?, ?, 't', 'review', 'x', 'x', 'x', 'director')",
            (n, board),
        )
    old.db.executemany(
        "INSERT INTO card_told (card_id, kind, key) VALUES (?, ?, ?)",
        ((1, "stage", '["review", "x"]'), (2, "stage", '["review", "y"]'), (1, "wake", '["review", "x"]'), (1, "line", '["review", "x"]')),
    )
    old.db.commit()
    old.db.close()
    ledger = Ledger(path, MIGRATIONS, migrate=True)
    assert [tuple(r) for r in ledger.db.execute("SELECT board, card_id, kind, key FROM board_told ORDER BY card_id")] == [
        ("b", 1, "stage", '["review", "x"]'),
        ("c", 2, "stage", '["review", "y"]'),
    ]
    assert [tuple(r) for r in ledger.db.execute("SELECT card_id, kind FROM card_told ORDER BY kind")] == [(1, "line"), (1, "wake")]
