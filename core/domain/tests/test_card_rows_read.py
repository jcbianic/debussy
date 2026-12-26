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

[[states]]
id = "dropped"
end = "failure"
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
    world.boards.pace.set_capacity("land", SetCapacity(value=1, state="landing"))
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


def test_who_works_on_a_board_and_who_serves_it_are_said_without_reading_a_card_whole(world, handed):
    world.define("land", BOARD)
    at_work, _, _ = cards(world, 1, type="work"), cards(world, 2), cards(world, 5, "done")
    with handed(world.ledger) as rows:
        assert world.boards.stewards.on_board("land").at_work == ["card-handler"]
        assert {r.agent: r.cards for r in world.boards.recruits.on_board("land")}["card-handler"] == len(at_work)
    assert whole(rows) == []  # on a board without `[watch]`, whose task steward is told of the cards themselves
    with handed(world.ledger) as rows:
        assert [c.id for c in world.cards.reads.agent_work("land", "card-handler").cards] == at_work
    assert whole(rows) == at_work  # its card, not the two nobody serves


def test_the_cards_a_steward_follows_come_newest_first_and_an_archived_one_is_not_put_aside(world):
    world.define("land", BOARD)
    first, second, third = cards(world, 3)
    for n in (first, third):
        world.cards.set(str(n), Change.aside())
    world.cards.set(str(third), Change.archived())
    kept, every = world.cards.reads.signals("land"), world.cards.reads.signals("land", archived=True)
    assert [(c.id, c.archived) for c in kept.cards] == [(second, False), (first, False)]
    assert [(c.id, c.archived) for c in every.cards] == [(third, True), (second, False), (first, False)]
    assert kept.aside == every.aside == [first]


def test_the_figures_of_a_board_read_the_moves_of_the_cards_that_ended_alone(world, handed):
    world.define("land", BOARD)
    cards(world, 3)
    ended = [*cards(world, 2, "done"), *cards(world, 1, "dropped")]
    with handed(world.ledger) as rows:
        figures = world.cards.reads.stats("land")
    assert (figures.delivered, figures.failed, figures.running) == (2, 1, 3)
    assert {int(r["owner_ref"]) for r in rows if {"owner_ref", "kind"} <= {*r.keys()} and r["kind"] == "state"} == {*ended}


def test_a_state_that_ends_the_cards_of_one_board_ends_none_of_another(world):
    world.define("land", BOARD)
    world.define("sea", BOARD.replace('end = "success"', "").replace('end = "failure"', 'end = "success"'))
    cards(world, 2, "done", type="work"), cards(world, 3, "done", type="work", board="sea")
    assert {b.board: b.running + b.queued for b in world.cards.reads.lines().boards} == {"land": 0, "sea": 3}


def test_what_awaits_on_every_board_goes_through_no_list_again_for_each_card(world):
    """The end states of every board, left out of one read of all their cards: a set asked of each card, never a list gone through for each."""
    for b in ("land", "sea", "air"):
        world.define(b, BOARD)
        cards(world, 2, board=b)
    connection = world.ledger.db.commit.__self__
    sent: list[str] = []
    connection.set_trace_callback(sent.append)
    world.cards.reads.awaiting()
    connection.set_trace_callback(None)
    lists = [s for s in sent if "json_each" in s and s.startswith("SELECT")]
    assert any(s.startswith("SELECT * FROM cards") and '[["' in s for s in lists)  # the read of every board's cards is among them
    for statement in lists:
        plan = {r["id"]: r for r in world.ledger.db.execute(f"EXPLAIN QUERY PLAN {statement}")}
        for step in plan.values():
            above = plan.get(step["parent"])
            assert not (step["detail"].startswith("SCAN json_each") and above and above["detail"].startswith("CORRELATED")), statement
