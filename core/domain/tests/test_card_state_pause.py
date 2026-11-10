"""A state's pause (ADR 0037): while it is paused no card is placed at it that was not there when it was paused; those that were keep
their places, the others are at it in line, in the order they entered, and are told their turn when the pause is lifted. Through the
interface, on an in-memory ledger."""

import pytest

from debussy.board import SetCapacity, SetPause
from debussy.card import NewCard
from debussy.kernel.errors import DomainError, Kind

LANDING = """
[board]
name = "Livraison"

[[types]]
id = "work"
label = "Travail"
orchestrator = "card-orchestrator"

[agents.card-orchestrator]
instructions = "Fais avancer la carte."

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


def new(w, to="landing"):
    c = w.cards.create(NewCard(title="Une carte", board="land")).id
    w.cards.set_state(str(c), to)
    return c


def pause(w, paused=True, state="landing"):
    return w.boards.set_pause("land", SetPause(state=state, paused=paused))


def activity(w, c):
    a = w.cards.get(str(c)).activity
    return a.word, a.turn, a.paused


def said(w, c):
    return [m.body for m in w.sessions.get(f"card-{c}").messages]


def test_cards_that_arrive_at_a_paused_state_wait_in_line_and_the_ones_there_keep_their_places(land):
    a = new(land)
    pause(land)
    b, c = new(land), new(land)
    assert [activity(land, x) for x in (a, b, c)] == [("running", 0, False), ("queued", 1, True), ("queued", 2, True)]
    line = land.cards.on_board("land").state_lines["landing"]
    assert (line.paused, line.placed, line.queue) == (True, [a], [b, c])
    assert "en pause" in said(land, b)[-1] and "n° 1" in said(land, b)[-1]
    assert not any("n°" in m for m in said(land, a))  # the one that was there is told nothing


def test_lifting_the_pause_places_the_waiting_cards_in_order_and_tells_each_its_turn_once(land):
    pause(land)
    a, b = new(land), new(land)
    land.cards.sweep()
    assert not any("À toi" in m for m in said(land, b))  # still paused
    pause(land, False)
    land.cards.sweep()
    assert [activity(land, x) for x in (a, b)] == [("running", 0, False)] * 2
    assert "À toi" in said(land, a)[-1] and "À toi" in said(land, b)[-1]
    n = len(said(land, b))
    land.cards.sweep()
    assert len(said(land, b)) == n


def test_a_pause_and_a_capacity_hold_together_and_nobody_is_moved_out(land):
    land.boards.set_capacity("land", SetCapacity(value=1, state="landing"))
    a = new(land)
    pause(land)
    b = new(land)
    land.boards.set_capacity("land", SetCapacity(value=2, state="landing"))
    assert (activity(land, a)[1], activity(land, b)[1]) == (0, 1)  # room for two, but the pause holds b
    pause(land, False)
    assert activity(land, b)[1] == 0
    pause(land)
    pause(land)  # pausing a paused state keeps the first time: the cards waiting stay in line
    assert land.boards.state_pause("land").keys() == {"landing"}


def test_a_pause_holds_one_state_alone(land):
    pause(land)
    on_build = new(land, "build")
    assert activity(land, on_build)[1:] == (0, False)
    assert land.boards.get("land").board.state_pause.keys() == {"landing"}
    pause(land, False)
    assert land.boards.get("land").board.state_pause == {}
    assert land.cards.on_board("land").state_lines == {}


@pytest.mark.parametrize("state", ["nowhere", "done"])
def test_a_state_the_board_does_not_declare_or_where_a_card_is_done_cannot_be_paused(land, state):
    with pytest.raises(DomainError) as e:
        pause(land, state=state)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "STATE")
    with pytest.raises(DomainError) as e:
        land.boards.set_pause("absent", SetPause(state="landing", paused=True))
    assert e.value.kind == Kind.NOT_FOUND
