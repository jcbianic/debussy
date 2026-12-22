"""`board.SCHEMA_V24` rebuilds `board_lots` so that a lot may be `abandoned` (card 647): the lots of before keep everything."""

import sqlite3

import pytest

from debussy.board import SCHEMA_V24
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS

LOTS = "SELECT board, folded, name, goal, state, born_after FROM board_lots ORDER BY rowid"
ABANDON = "UPDATE board_lots SET state='abandoned' WHERE folded='b'"


@pytest.mark.proves("647:C10")
def test_the_lots_of_before_keep_their_state_their_order_and_their_conversations(tmp_path):
    path = tmp_path / "old.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(SCHEMA_V24)], migrate=True)
    rows = [
        ("p", "v1.0", "v1.0", "Un", "landed", 7),  # ranks like `1.0`: the order they were set in decides
        ("p", "1.0", "1.0", "", "landed", 0),
        ("p", "b", "B", "but", "open", 3),
    ]
    old.db.executemany("INSERT INTO board_lots (board, folded, name, goal, state, born_after) VALUES (?, ?, ?, ?, ?, ?)", rows)
    old.db.commit()
    with pytest.raises(sqlite3.IntegrityError):
        old.db.execute(ABANDON)
    old.db.rollback()
    old.db.close()
    new = Ledger(path, MIGRATIONS, migrate=True)
    assert [tuple(r) for r in new.db.execute(LOTS)] == rows
    new.db.execute(ABANDON)
