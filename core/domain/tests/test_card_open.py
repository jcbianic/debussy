"""The cards a board has open: those not archived at a state that is not an end of the board, whatever is searched (`CardsOnBoard.open`).
Through the interface, on an in-memory ledger."""

import pytest

from debussy.card import Change, NewCard

BOARD = """
[board]
name = "Livraison"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"

[[states]]
id = "dropped"
end = "failure"
"""


@pytest.fixture
def land(world):
    world.define("land", BOARD)
    return world


def new(w, title="Une carte"):
    return w.cards.create(NewCard(title=title, board="land")).id


def test_without_an_end_state_every_card_is_open(land):
    new(land), new(land)
    on = land.cards.reads.on_board("land")
    assert (on.open, on.total) == (2, 2)


def test_the_cards_at_an_end_state_are_not_open(land):
    a, b, c = new(land), new(land), new(land)
    land.cards.set(str(a), Change.to_state("done"))
    land.cards.set(str(b), Change.to_state("dropped"))
    on = land.cards.reads.on_board("land")
    assert (on.open, on.total) == (1, 3) and c


def test_an_archived_card_is_not_open(land):
    a = new(land)
    new(land)
    land.cards.set(str(a), Change.archived())
    assert land.cards.reads.on_board("land").open == 1


def test_what_is_searched_does_not_change_it(land):
    new(land, "alpha"), new(land, "beta")
    on = land.cards.reads.on_board("land", query="alpha")
    assert (on.open, on.total) == (2, 1)


def test_a_card_off_the_path_counts_while_it_is_not_at_an_end(land):
    a = new(land)
    land.cards.set(str(a), Change.to_state("dropped"))
    land.define("land", BOARD.replace('[[states]]\nid = "dropped"\nend = "failure"\n', ""))  # its state is gone: the card is a stray
    on = land.cards.reads.on_board("land")
    assert on.open == 1 and len(on.strays) == 1
