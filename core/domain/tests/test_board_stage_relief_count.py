"""The notice a stage steward gets says where it stands in the engine's relief count (card 583): « carte k sur N », read where the relief reads it.
Through the interface, as `test_card_stage_steward_relief_after.py`."""

import pytest

from debussy.card import Change, NewCard

BOARD = """
[board]
name = "Tempo"

[[types]]
id = "work"

[[states]]
id = "build"

[[states]]
id = "landing"
steward = "promoter"
{extra}
[[states]]
id = "prod"
end = "success"
"""


def landing(world, n):
    world.define("tempo", BOARD.format(extra=f"steward_relieve_after = {n}\n" if n else ""))
    return world


def land(w):
    c = w.cards.create(NewCard(title="Une carte", board="tempo")).id
    w.cards.set(str(c), Change.to_state("landing"))


def finish(w):
    (a,) = [x for x in w.assignments.list(owner="board:tempo").assignments if x.role == "promoter"]
    w.agent.finish(w.sessions.get(a.current.id).runs[-1].id, result="Fait.")
    w.sessions.sweep()


def tick(w):
    w.at = f"2026-11-{w.day:02d}T10:00:00Z"
    w.day += 1


@pytest.fixture
def two(world):
    world.day = 1
    return landing(world, 2)


def said(w):
    return w.agent.launches[-1][0].prompt


@pytest.mark.proves("583:C2")
def test_the_notice_of_the_kth_card_says_k_of_n_and_never_to_stop_by_itself(two):
    tick(two)
    land(two)
    assert "carte 1 sur 2" in said(two) and "Ne refuse ni ne laisse" in said(two)
    finish(two)
    tick(two)
    land(two)
    assert "carte 2 sur 2" in said(two)


@pytest.mark.proves("583:C2")
def test_a_state_without_a_relief_count_says_nothing_of_it(world):
    landing(world, 0)
    land(world)
    assert "Ta relève" not in said(world)
