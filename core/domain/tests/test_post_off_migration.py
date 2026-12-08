"""The stewards' switches are Board's (card 410, T1): the migration takes over the rows Card kept in `card_off` that are no routine's (`watch`,
`stage:<state>`), into `board_post_off`, and Card drops `card_off`. What a board had switched off stays off, since the same instant."""

from debussy import card as card_brick
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS

BEFORE = MIGRATIONS[: MIGRATIONS.index(card_brick.SCHEMA_V26) + 1]  # the ledger as it was, Card still keeping the switches
OFF = (("b", "watch", "t1"), ("b", "stage:review", "t2"), ("c", "stage:done", "t3"))


def test_the_switches_of_the_stewards_pass_to_board_and_card_drops_its_table(tmp_path):
    path = tmp_path / "l.sqlite"
    old = Ledger(path, BEFORE, migrate=True)
    old.db.executemany("INSERT INTO card_off (board, what, since) VALUES (?, ?, ?)", OFF)
    old.db.close()
    ledger = Ledger(path, MIGRATIONS, migrate=True)
    assert [tuple(r) for r in ledger.db.execute("SELECT board, post, since FROM board_post_off ORDER BY board, post")] == sorted(OFF)
    tables = {r[0] for r in ledger.db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert "card_off" not in tables
