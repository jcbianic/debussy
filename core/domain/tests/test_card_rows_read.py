"""What the reads of a board's cards ask of the ledger: the cards they decide on or show, the board's delivered ones only where a rule is
on their state (a limit, a pause), and never a whole card for its number. The pass runs within two seconds of every write, in the process that answers the console: a card it reads for
nothing is a card every open page waits for. Counted in the rows the ledger hands over (`handed`), through the interface."""

import pytest

from debussy.board import SetCapacity
from debussy.card import Change, NewCard

BOARD = """
[board]
name = "Livraison"

[[types]]
id = "work"
handler = "card-handler"

[[types]]
id = "note"

[[states]]
id = "todo"

[[states]]
id = "landing"

[[states]]
id = "done"
end = "success"
"""


def whole(rows):
    """The numbers of the cards read whole, brief and all, one a row (`state_at`: of a card, no other table has it beside a brief)."""
    return sorted(r["id"] for r in rows if {"brief", "state_at"} <= {*r.keys()})


def cards(w, n, state="", type="note", board="land"):
    made = [w.cards.create(NewCard(title="Une carte", board=board, type=type)).id for _ in range(n)]
    for id in made if state else ():
        w.cards.set(str(id), Change.to_state(state))
    return made


@pytest.mark.parametrize("delivered", [1, 12])
def test_the_pass_reads_no_delivered_card_and_each_live_one_once(world, handed, delivered):
    world.define("land", BOARD)
    live, _ = cards(world, 3), cards(world, delivered, "done")
    with handed(world.ledger) as rows:
        world.cards.sweep()
    assert whole(rows) == live


def test_a_board_with_a_limited_state_reads_again_the_cards_in_its_line_alone(world, handed):
    world.define("land", BOARD)
    world.boards.set_capacity("land", SetCapacity(value=1, state="landing"))
    todo, landing, _ = cards(world, 3), cards(world, 2, "landing"), cards(world, 5, "done")
    with handed(world.ledger) as rows:
        world.cards.sweep()
    assert whole(rows) == sorted([*todo, *landing, *landing])


def test_a_post_reads_again_the_requests_that_wake_it_alone(world, handed):
    world.define("land", BOARD)
    post = world.post_of("land")
    waiting, begun, dropped = (cards(world, 2, state, type="", board=post) for state in ("", "en-cours", "sans-suite"))
    world.cards.sweep()  # each request is told once: what is left to read is who was
    world.cards.set(str(begun[0]), Change.titled("Une autre"))  # a pass on a ledger that has not moved reads nothing
    with handed(world.ledger) as rows:
        world.cards.sweep()
    assert whole(rows) == sorted([*waiting, *waiting, *begun]) and dropped


def test_a_parent_card_and_a_blocked_one_are_read_again_and_their_board_is_not(world, handed):
    world.define("land", BOARD)
    mother, blocked, blocker = cards(world, 3)
    cards(world, 5, "done")
    child = world.cards.create(NewCard(title="Une sous-carte", board="land", type="note", parent=mother)).id
    world.cards.set(str(blocked), Change.blocked(str(blocker), on=True))
    with handed(world.ledger) as rows:
        world.cards.sweep()
    assert whole(rows) == sorted([mother, blocked, blocker, child, mother, blocked])
