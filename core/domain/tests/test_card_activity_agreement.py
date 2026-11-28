"""A card's activity is one reading, whoever asks (card 234): a card in line says the same rank on its page, on its board (whole or
filtered by a search or by an agent) and in a listing, and a filtered board's header counts the whole board. Through the interface,
on an in-memory ledger."""

import pytest

from debussy.board import SetCapacity
from debussy.card import NewCard

BOARD = """
[board]
name = "Accord"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[types]]
id = "other"
label = "Autre"
handler = "other-handler"

[[states]]
id = "build"

[[states]]
id = "landing"

[[states]]
id = "done"
end = "success"
"""


@pytest.fixture
def agree(world):
    world.define("agree", BOARD)
    return world


def new(w, title, type="work"):
    return w.cards.create(NewCard(title=title, board="agree", type=type)).id


def placed(on):
    return {p.card.id: p for col in on.columns for s in col.states for p in s.cards}


def said(activity):
    return activity.word, activity.turn


def test_a_queued_card_says_the_same_rank_on_its_page_and_on_its_board_searched(agree):
    agree.boards.set_capacity("agree", SetCapacity(value=1))
    new(agree, "Alpha")
    new(agree, "Beta")
    gamma = new(agree, "Gamma")
    on_page = said(agree.cards.get(str(gamma)).activity)
    assert on_page == ("queued", 2)
    assert said(placed(agree.cards.on_board("agree", query="Gamma"))[gamma].activity) == on_page


def test_a_card_in_line_at_its_state_says_the_same_rank_on_its_page_and_on_its_board_by_agent(agree):
    agree.boards.set_capacity("agree", SetCapacity(value=1, state="landing"))
    a = new(agree, "A", "work")
    b, c = new(agree, "B", "other"), new(agree, "C", "other")
    for x in (a, b, c):
        agree.cards.set_state(str(x), "landing")
    on_page = said(agree.cards.get(str(c)).activity)
    assert on_page == ("queued", 2)
    assert said(placed(agree.cards.on_board("agree", agent="other-handler"))[c].activity) == on_page


def test_the_capacity_header_of_a_filtered_board_counts_the_whole_board(agree):
    agree.boards.set_capacity("agree", SetCapacity(value=2))
    new(agree, "Alpha")
    new(agree, "Beta", "other")
    new(agree, "Gamma")
    whole = agree.cards.on_board("agree")
    assert (whole.turns.active, whole.turns.queue) != ([], [])
    for narrowed in (agree.cards.on_board("agree", query="Gamma"), agree.cards.on_board("agree", agent="other-handler")):
        assert narrowed.turns == whole.turns
        assert narrowed.state_lines == whole.state_lines
