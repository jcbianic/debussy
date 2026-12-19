"""A board's capacity for one of its states (ADR 0034, completed): at most that many cards at the state at once, the others at it in line,
in the order they entered it. A card in line is told by its handler's messages: its rank when it enters, then its turn when the
place frees (the engine's pass, `Cards.sweep`, tells it once). Through the interface, on an in-memory ledger."""

import pytest

from debussy.board import SetCapacity
from debussy.card import Change, NewCard, Split, SubCard
from debussy.kernel.errors import DomainError, Kind

LANDING = """
[board]
name = "Livraison"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[states]]
id = "build"

[[states]]
id = "landing"

[[states]]
id = "done"
end = "success"
"""


@pytest.fixture
def land(world):
    world.define("land", LANDING)
    return world


def new(w):
    return w.cards.create(NewCard(title="Une carte", board="land")).id


def line(w, n, state="landing"):
    w.boards.set_capacity("land", SetCapacity(value=n, state=state))


def word(w, c):
    a = w.cards.get(str(c)).activity
    return a.word, a.turn


def said(w, c):
    return [m.body for m in w.sessions.get(f"card-{c}").messages]


def test_a_state_without_capacity_lets_every_card_in_and_tells_none(land):
    a, b = new(land), new(land)
    land.cards.set(str(a), Change.to_state("landing"))
    land.cards.set(str(b), Change.to_state("landing"))
    assert word(land, b)[1] == 0
    assert not any("en file" in m for m in said(land, b))


def test_the_second_card_to_a_full_state_enters_it_in_line_and_is_told_its_rank(land):
    line(land, 1)
    a, b, c = new(land), new(land), new(land)
    for x in (a, b, c):
        land.cards.set(str(x), Change.to_state("landing"))
    assert [land.cards.get(str(x)).card.state for x in (a, b, c)] == ["landing"] * 3  # nothing is refused
    assert [word(land, x)[1] for x in (a, b, c)] == [0, 1, 2]
    assert word(land, b)[0] == "queued" and word(land, c)[0] == "queued"
    assert "n° 1" in said(land, b)[-1] and "carte " + str(a) in said(land, b)[-1]
    assert "n° 2" in said(land, c)[-1]
    assert not any("n°" in m for m in said(land, a))  # the first has its place: told nothing


def test_a_freed_place_goes_once_to_the_oldest_in_line_by_the_pass(land):
    line(land, 1)
    a, b, c = new(land), new(land), new(land)
    for x in (a, b, c):
        land.cards.set(str(x), Change.to_state("landing"))
    land.cards.sweep()
    assert not any("À toi" in m for m in said(land, b))  # the place is still taken
    land.cards.set(str(a), Change.to_state("done"))
    land.cards.sweep()
    assert "À toi" in said(land, b)[-1] and word(land, b)[1] == 0 and word(land, c)[1] == 1
    n = len(said(land, b))
    land.cards.sweep()
    assert len(said(land, b)) == n  # told once, never again
    land.cards.set(str(b), Change.archived())  # an archived card frees its place too
    land.cards.sweep()
    assert "À toi" in said(land, c)[-1]


def test_a_card_that_leaves_the_state_and_comes_back_goes_to_the_end_of_the_line(land):
    line(land, 1)
    a, b = new(land), new(land)
    for x in (a, b):
        land.cards.set(str(x), Change.to_state("landing"))
    land.cards.set(str(a), Change.to_state("build"))
    assert word(land, b)[1] == 0
    land.cards.set(str(a), Change.to_state("landing"))
    assert word(land, a)[1] == 1  # b took the place when a left it


def test_lowering_the_capacity_interrupts_nobody_and_lifting_it_frees_the_line(land):
    a, b, c = new(land), new(land), new(land)
    for x in (a, b, c):
        land.cards.set(str(x), Change.to_state("landing"))
    line(land, 1)
    assert [word(land, x)[1] for x in (a, b, c)] == [0, 1, 2]  # the first holds its place; the others wait
    line(land, 0)
    land.cards.sweep()
    assert [word(land, x)[1] for x in (a, b, c)] == [0, 0, 0]


def test_the_board_says_its_states_capacity_and_the_state_must_exist(land):
    line(land, 2)
    assert land.boards.get("land").board.state_capacity == {"landing": 2}
    assert land.cards.reads.on_board("land").state_lines["landing"].capacity == 2
    line(land, 0)
    assert land.boards.get("land").board.state_capacity == {}
    with pytest.raises(DomainError) as e:
        line(land, 1, "nowhere")
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "STATE")


def test_a_card_put_aside_leaves_its_state_s_only_place_to_the_next_at_the_next_pass(land):
    line(land, 1)
    a, b = new(land), new(land)
    for x in (a, b):
        land.cards.set(str(x), Change.to_state("landing"))
    assert word(land, b)[1] == 1
    land.cards.set(str(a), Change.aside())
    land.cards.sweep()
    assert word(land, b)[1] == 0 and "À toi" in said(land, b)[-1]
    assert land.cards.get(str(a)).activity.turn == 0  # a card put aside waits for no place


def test_a_card_resumed_at_a_full_state_queues_behind_the_one_that_took_its_place(land):
    line(land, 1)
    a, b, c = new(land), new(land), new(land)
    for x in (a, b):
        land.cards.set(str(x), Change.to_state("landing"))
    land.cards.set(str(a), Change.aside())
    land.cards.sweep()
    land.cards.set(str(c), Change.to_state("landing"))
    land.cards.set(str(a), Change.aside(on=False))
    land.cards.sweep()
    assert [word(land, x)[1] for x in (a, b, c)] == [2, 0, 1]  # b keeps the place it took; a, resumed after c entered, is behind c


def test_a_capacity_on_a_state_the_board_no_longer_declares_draws_no_line(land):
    line(land, 2, "build")
    assert "build" in land.cards.reads.on_board("land").state_lines
    land.boards.edit("land", LANDING.replace('[[states]]\nid = "build"\n\n', ""))
    assert "build" not in land.cards.reads.on_board("land").state_lines


# ------------------------------------------------------------------------- a mother holds no place and waits for none (card 573)

MOTHERS = """
[board]
name = "Mères"

[[types]]
id = "work"
handler = "card-handler"

[[types]]
id = "large"
handler = "card-handler"
states = ["build", "landing", "done"]
from = { done = ["build", "landing"] }

[[states]]
id = "build"

[[states]]
id = "landing"

[[states]]
id = "done"
end = "success"
when = { children = "ended" }

[split]
parent = "large"
"""


def test_a_mother_brought_back_to_a_full_state_takes_no_place_and_waits_in_no_line(world):
    world.define("land", MOTHERS)
    world.cards.create(NewCard(title="Mère", board="land"))
    world.cards.split("1", Split(cards=[SubCard(title="A"), SubCard(title="B")]))  # the mother is 1, her sub-cards 2 and 3
    line(world, 1)
    world.cards.set("2", Change.to_state("landing"))
    world.cards.set("3", Change.to_state("landing"))  # the mother is brought back to `landing` with them
    assert world.cards.get("1").card.state == "landing"
    world.cards.sweep()
    assert (word(world, 2)[1], word(world, 3)[1]) == (0, 1)  # the first sub-card has the place, the second is in line behind it alone
    assert word(world, 1)[1] == 0 and not any("en file" in m for m in said(world, 1))
    held = world.cards.reads.on_board("land")
    assert held.state_lines["landing"].placed == [2] and held.state_lines["landing"].queue == [3]
