"""A lot declared before a lot knew from when its conversations are its own (card 635) takes them all."""

import pytest

from debussy.board import SCHEMA_V23
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS


@pytest.mark.proves("635:C3")
def test_a_lot_declared_before_keeps_every_conversation(tmp_path):
    path = tmp_path / "old.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(SCHEMA_V23)], migrate=True)
    old.db.execute("INSERT INTO board_lots (board, folded, name) VALUES ('p', '1.9.0', '1.9.0')")
    old.db.commit()
    old.db.close()
    new = Ledger(path, MIGRATIONS, migrate=True)
    assert [r[0] for r in new.db.execute("SELECT born_after FROM board_lots")] == [0]
