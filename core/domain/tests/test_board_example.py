"""The example board `docs/examples/self.toml` (ADR 0021) reads with the grammar, and a card goes through it whole: framed, decided on,
built, shown, sent back, validated, landed and delivered, moved by its orchestrator, the Director deciding."""

from pathlib import Path

import pytest

from debussy.board import model
from debussy.card import Decide, NewCard, Write
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError

EXAMPLES = Path(__file__).resolve().parents[3] / "docs" / "examples"
EXAMPLE = EXAMPLES / "self.toml"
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


def test_the_card_part_of_the_release_board_reads_and_its_question_is_answered_by_naming_it(world):
    """The release board's `lanes` come with the Lane brick; what it declares for its cards reads now (`answers`, ADR 0024 D13)."""
    text = (EXAMPLES / "release.toml").read_text()
    cards = text.split("# Les lanes du board", 1)[0]
    assert "[[lanes" not in cards and "answers" in cards
    assert [(t.id, [(k.id, k.by, k.answers) for k in t.journal]) for t in model.parse(cards).cards.types] == [
        ("idea", [("question", "session", ""), ("answer", "director", "question")]),
        ("lot", [("question", "session", ""), ("answer", "director", "question")]),
    ]
    world.define("release", cards)
    c = str(world.cards.create(NewCard(title="Une idée", board="release")).id)
    asked = world.cards.write(c, Write(kind="question", text="Une page ou deux ?"), ORCHESTRATOR).entry
    assert [(w.id, w.kind) for w in world.cards.get(c).waiting] == [(asked.id, "question")]
    assert world.cards.get(c).activity.word == "awaits"
    world.cards.write(c, Write(kind="answer", text="Une seule.", to=asked.id), DIRECTOR)
    assert world.cards.get(c).waiting == [] and world.cards.get(c).activity.word == "running"
