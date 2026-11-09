"""The example board `docs/examples/self.toml` (ADR 0021) reads with the grammar, and a card goes through it whole: framed, decided on,
built, shown, sent back, validated, landed and delivered, moved by its orchestrator, the Director deciding."""

from pathlib import Path

import pytest

from debussy.card import Decide, NewCard
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError

EXAMPLE = Path(__file__).resolve().parents[3] / "docs" / "examples" / "self.toml"
ORCHESTRATOR = Caller("session", "id-0001")  # the first card's orchestrator, the world's first session


def test_the_example_board_reads_and_a_card_goes_through_it_whole(world, tmp_path):
    b = world.define("self", EXAMPLE.read_text())
    assert [s.id for s in b.states] == ["framing", "build", "validation", "landing", "delivered", "closed"]
    assert b.types[0].orchestrator is not None and [x.id for x in b.types[0].decisions] == ["framing", "validation"]
    assert [s.id for s in b.states if s.end] == ["delivered", "closed"] and b.activity.late == 60
    c = str(world.cards.create(NewCard(title="Une idée", board="self")).id)
    assert world.cards.get(c).orchestrator is not None

    def deposit(type):
        f = tmp_path / f"{type}.md"
        f.write_text(type)
        world.cards.deposit(c, type, f, ORCHESTRATOR)

    def move(to):
        return world.cards.set_state(c, to, ORCHESTRATOR).state

    def decide(decision, option, note=""):
        world.cards.decide(c, Decide(decision=decision, option=option, note=note), DIRECTOR)

    deposit("framing")
    assert [x.id for x in world.cards.get(c).awaited] == ["framing"]
    decide("framing", "revise", "Plus petit.")
    with pytest.raises(DomainError):
        move("build")  # not green: the orchestrator reframes
    deposit("framing")
    decide("framing", "go")
    assert move("build") == "build"
    with pytest.raises(DomainError):
        move("validation")  # no demo yet
    deposit("demo")
    assert move("validation") == "validation"
    decide("validation", "fix", "Le bouton est mal placé.")
    assert move("build") == "build"
    deposit("demo")
    assert move("validation") == "validation"
    decide("validation", "ok")
    with pytest.raises(DomainError):
        move("landing")  # the Director validated, but no pull request is declared on the card yet
    world.cards.deposit(c, "pr", caller=ORCHESTRATOR, url="https://github.com/acme/produit/pull/12", title="Une idée")
    assert move("landing") == "landing" and move("delivered") == "delivered"
    with pytest.raises(DomainError):
        move("closed")  # a card delivered is not closed afterwards
