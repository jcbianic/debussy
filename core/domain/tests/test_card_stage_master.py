"""A state's stage master (ADR 0040): the agent a board's state names by its role, owned by the board, told each card that enters the
state. A message, never a barrier; one the pause refused is told by the engine's pass, once. Through the interface, on an in-memory ledger."""

import pytest

from debussy.card import NewCard
from debussy.kernel.errors import DomainError

TEMPO = """
[board]
name = "Tempo"

[[types]]
id = "work"
label = "Travail"

[[states]]
id = "build"

[[states]]
id = "staging"
master = "promoter"

[[states]]
id = "prod"
end = "success"

[agents.promoter]
instructions = "Prépare la PR de promotion vers main."
"""


@pytest.fixture
def tempo(world):
    world.define("tempo", TEMPO)
    return world


def new(w):
    return w.cards.create(NewCard(title="Une carte", board="tempo")).id


def promoter(w):
    return [a for a in w.assignments.list(owner="board:tempo").assignments if a.role == "promoter"]


def said(w):
    return [m.body for m in w.sessions.get(promoter(w)[0].current.id).messages]


def test_a_card_entering_the_state_births_its_master_and_tells_it_the_card(tempo):
    c = new(tempo)
    assert promoter(tempo) == []  # the state is not entered yet
    tempo.cards.set_state(str(c), "staging")
    (a,) = promoter(tempo)
    assert (a.name, a.owner) == ("stage-tempo-staging", "board:tempo")
    assert f"carte {c}" in said(tempo)[-1] and "build" in said(tempo)[-1]


def test_the_next_card_wakes_the_same_master_and_names_the_cards_already_there(tempo):
    a, b = new(tempo), new(tempo)
    tempo.cards.set_state(str(a), "staging")
    tempo.cards.set_state(str(b), "staging")
    assert len(promoter(tempo)) == 1
    assert f"carte {b}" in said(tempo)[-1] and f"{a}" in said(tempo)[-1]


def test_a_state_without_a_master_tells_no_one(tempo):
    c = new(tempo)
    tempo.cards.set_state(str(c), "prod")
    assert promoter(tempo) == []


def test_the_pass_tells_once_a_card_the_pause_refused(tempo):
    c = new(tempo)
    tempo.paused = True
    tempo.cards.set_state(str(c), "staging")  # nothing is refused to the card
    assert tempo.cards.get(str(c)).card.state == "staging" and not any(a.current for a in promoter(tempo))
    tempo.cards.sweep()
    assert not any(a.current for a in promoter(tempo))  # still paused: nothing told
    tempo.paused = False
    tempo.cards.sweep()
    n = len(said(tempo))
    assert f"carte {c}" in said(tempo)[-1]
    tempo.cards.sweep()
    assert len(said(tempo)) == n  # told once


def test_a_card_that_comes_back_to_the_state_is_told_again(tempo):
    c = new(tempo)
    tempo.cards.set_state(str(c), "staging")
    tempo.cards.set_state(str(c), "build")
    n = len(said(tempo))
    tempo.cards.set_state(str(c), "staging")
    assert len(said(tempo)) == n + 1


def test_a_board_whose_state_names_an_undeclared_role_does_not_read(world):
    with pytest.raises(DomainError) as e:
        world.boards.check(TEMPO.replace('master = "promoter"', 'master = "inconnu"'))
    assert "states[1].master" in e.value.why
