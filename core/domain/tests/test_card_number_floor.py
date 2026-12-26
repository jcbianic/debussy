"""A card's number is never given twice (card 322): after a ledger put back to an older backup, the next card takes a number above every
card folder and bench the machine still holds. Through `Cards`, wired again on the ledger as a restart would."""

import pytest

from debussy.board import post_of
from debussy.card import Cards, NewCard

BOARD = """
[board]
name = "Auto"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "framing"
"""


def rewired(world, folders, benches) -> Cards:
    return Cards(
        world.ledger,
        world.sessions,
        world.assignments,
        world.boards,
        cycle_for=world.boards.cycles,
        post_of=post_of,
        confined=lambda thread: False,
        media=world.media,
        gh=world.cards.arming._gh,
        folders=folders,
        benches=benches,
    )


@pytest.mark.proves("322:C5")
def test_a_card_born_on_a_restored_ledger_takes_a_number_above_every_card_folder(world, tmp_path):
    world.define("auto", BOARD)
    world.cards.create(NewCard(title="un", board="auto")), world.cards.create(NewCard(title="deux", board="auto"))
    folders, benches = tmp_path / "cards", tmp_path / ".cards"
    (folders / "7").mkdir(parents=True), (benches / "9").mkdir(parents=True)
    cards = rewired(world, folders, benches)
    assert cards.create(NewCard(title="trois", board="auto")).id == 10


def test_a_ledger_with_no_card_yet_starts_above_the_folders(world, tmp_path):
    world.define("auto", BOARD)
    folders = tmp_path / "cards"
    (folders / "4").mkdir(parents=True)
    assert rewired(world, folders, None).create(NewCard(title="un", board="auto")).id == 5


def test_a_counter_already_above_the_folders_is_left_as_it_is(world, tmp_path):
    world.define("auto", BOARD)
    for n in range(20):
        world.cards.create(NewCard(title=str(n), board="auto"))
    folders = tmp_path / "cards"
    (folders / "7").mkdir(parents=True)
    cards = rewired(world, folders, None)
    assert cards.create(NewCard(title="vingt et un", board="auto")).id == 21
