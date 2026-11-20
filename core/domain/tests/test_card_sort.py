"""A state's sort (card 84): the order of the cards a board's page shows at one of its states, ruled by its file's `sort`.
Through the interface, on an in-memory ledger shared with `Boards`."""

from debussy.card import NewCard

SORT = """
[board]
name = "Sort"

[[types]]
id = "idea"
label = "Idée"

[[states]]
id = "todo"

[[states]]
id = "doing"

[[states]]
id = "done"
end = "success"
"""


def new(w, board="sort"):
    return w.cards.create(NewCard(title="Une carte", board=board)).id


def numbers(w, state, board="sort"):
    """The numbers of the cards a board's page shows at `state`, in the order it shows them."""
    on = w.cards.on_board(board)
    return [p.card.id for col in on.columns for s in col.states if s.state == state for p in s.cards]


def test_a_state_that_declares_no_sort_keeps_its_cards_newest_first(world):
    world.define("sort", SORT)
    cards = [new(world) for _ in range(5)]
    for c in (cards[3], cards[1]):
        world.cards.set_state(str(c), "doing")
    assert numbers(world, "todo") == [cards[4], cards[2], cards[0]]
    assert numbers(world, "doing") == [cards[3], cards[1]]
