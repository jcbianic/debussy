"""What waits on a board (`Cards.waiting`): every card not archived that waits, whatever the reason (the board is full, the card is
not started, its state is full or paused, a gate holds its handler), each with its reason, its place in line and since when;
computed once in the brick, whatever the search of the board's page. Through the interface, on an in-memory ledger."""

from debussy.board import SetCapacity, SetPause
from debussy.card import NewCard, Split, SubCard
from debussy.session import Start, Tell

WAIT = """
[board]
name = "Attente"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "landing"

[[states]]
id = "done"
end = "success"
"""


def new(w, title="Une carte"):
    return w.cards.create(NewCard(title=title, board="wait")).id


def reasons(w):
    return {x.card: (x.reason, x.rank) for x in w.cards.waiting("wait").cards}


def test_a_board_without_limit_shows_what_waits_by_every_reason_a_search_changes_nothing(world):
    world.define("wait", WAIT)
    world.boards.set_capacity("wait", SetCapacity(value=1, state="landing"))
    world.paused = True  # the pass is held: no handler starts
    framing = [new(world) for _ in range(4)]
    placed, first, second = (new(world) for _ in range(3))
    for c in (placed, first, second):
        world.cards.set_state(str(c), "landing")
    world.paused = False
    for name in "abcd":  # Session's capacity is full: the next handler is held by a soft gate
        world.sessions.tell(Tell(name=name, text="x", start=Start(cwd="/w")))
    held = new(world)

    assert world.cards.on_board("wait").turns.queue == []  # the board has no limit: what it calls its queue is empty
    waits = world.cards.waiting("wait").cards
    assert len(waits) == 8
    assert reasons(world) == {
        **dict.fromkeys((*framing, placed), ("start", 0)),
        first: ("state", 1),
        second: ("state", 2),
        held: ("gate", 0),
    }
    assert all(w.since for w in waits) and waits[0].title == "Une carte"
    world.cards.on_board("wait", "introuvable")  # a search narrows the board's page, never the line
    assert len(world.cards.waiting("wait").cards) == 8


def test_a_full_board_queues_its_cards_by_rank_first_and_a_paused_board_or_state_queues_the_rest(world):
    world.define("wait", WAIT)
    world.boards.set_capacity("wait", SetCapacity(value=1))
    running, next_, after = new(world), new(world), new(world)
    assert reasons(world) == {next_: ("capacity", 1), after: ("capacity", 2)}
    assert [w.card for w in world.cards.waiting("wait").cards] == [next_, after]
    world.cards.set_state(str(running), "done")
    world.boards.set_pause("wait", SetPause(paused=True))
    assert reasons(world) == {next_: ("paused", 1), after: ("paused", 2)}  # the board is paused: none starts


def test_a_paused_state_queues_the_cards_that_enter_it(world):
    world.define("wait", WAIT)
    a, b = new(world), new(world)
    world.boards.set_pause("wait", SetPause(paused=True, state="landing"))
    for c in (a, b):
        world.cards.set_state(str(c), "landing")
    assert reasons(world) == {a: ("paused", 1), b: ("paused", 2)}


def test_nothing_waits_on_a_board_where_every_card_has_its_place(world):
    world.define("wait", WAIT)
    new(world)
    assert world.cards.waiting("wait").cards == []


def test_a_split_s_cards_drawn_in_their_group_wait_as_any_other(world):
    world.define("wait", WAIT)
    world.paused = True  # the pass is held: no handler starts
    mother = new(world)
    world.cards.split(str(mother), Split(cards=[SubCard(title="Lien"), SubCard(title="Rendu")]))
    on = world.cards.on_board("wait")
    assert sorted(p.card.id for col in on.columns for g in col.groups for p in g.cards) == [mother, mother + 1, mother + 2]
    assert reasons(world) == dict.fromkeys((mother, mother + 1, mother + 2), ("start", 0))  # none of them hides in a group
