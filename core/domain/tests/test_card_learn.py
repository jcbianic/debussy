"""`Cards.create(Learn(…))`: an agent learns when the Director asks it, and the learning is a card of the instance's own board (ADR 0042, D8, amended
by card 168): born at the board's first type, its brief what `Assignments.learning_brief` says, its handler started, the agent it makes
learn kept apart (`cards.learns`). Through the interface, on the world's ledger (a FakeAgent runs nothing); no assignment `hr` is born."""

import pytest

from conftest import write_agent
from debussy.agent import AssignmentTell, Birth, Learning
from debussy.board import HANDLER_ROLE
from debussy.card import Change, Learn, NewCard
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.text import TITLE_MAX

SELF = """
[board]
name = "Auto-amélioration"
self = true

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"
"""

FILE = 'instructions = "Tu mènes."\nmodel = "sonnet"\n'
PERSONA = 'name = "Ravel"\n'


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value


@pytest.fixture
def learnable(world):
    """The instance's own board, and `lead`, declared and played once."""
    world.define("own", SELF)
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    write_agent(folder, "lead", FILE, PERSONA)
    world.registry.adopt(["lead"], "agent")
    world.played = world.assignments.tell(
        AssignmentTell(name="lead-1", text="go", birth=Birth(role="lead", owner="ticket:1", title="Mène le ticket 1"))
    )
    return world


def test_a_learning_is_a_card_of_the_instance_s_own_board_asked_by_the_director(learnable):
    w = learnable
    brief = w.assignments.learning_brief("lead", Learning(among="all"))
    card = w.cards.create(Learn("lead", Learning(among="all")))
    assert (card.board, card.board_name, card.type, card.state) == ("own", "Auto-amélioration", "work", "framing")
    assert (card.requester, card.title, card.brief) == ("director", "Apprendre : Ravel", brief)
    assert (card.learns, card.learns_name) == ("lead", "Ravel")
    detail = w.cards.get(str(card.id))
    assert (detail.card.learns, detail.card.learns_name) == ("lead", "Ravel")
    assert [(line.kind, line.text) for line in w.cards.get(str(card.id)).journal][:1] == [("created", "Apprendre : Ravel")]
    o = detail.handler
    assert o is not None and o.role == HANDLER_ROLE
    first = w.sessions.get(o.name).messages[0].body
    assert "## Ta carte : 1 « Apprendre : Ravel »" in first and "toutes ses affectations" in first
    assert not [a for a in w.assignments.list().assignments if a.role == "hr"]
    assert w.lock_free()


def test_a_second_learning_of_the_same_agent_is_refused_while_the_first_is_open_and_names_it(learnable):
    w = learnable
    first = w.cards.create(Learn("lead", Learning(among="all")))
    e = refusal(lambda: w.cards.create(Learn("lead", Learning(among="all"))))
    assert (e.kind, e.code) == (Kind.REFUSED, "LEARNING") and f"la carte {first.id}" in e.why
    assert [c.id for c in w.cards.list(board="own").cards] == [first.id]  # nothing was born
    w.cards.set(str(first.id), Change.to_state("done"))
    second = w.cards.create(Learn("lead", Learning(among="all")))  # the first ended
    assert second.id == first.id + 1
    w.cards.set(str(second.id), Change.archived())
    assert w.cards.create(Learn("lead", Learning(among="all"))).id == second.id + 1  # the second archived


def test_a_learning_of_another_agent_is_not_held_by_the_first(learnable):
    w = learnable
    w.assignments.tell(AssignmentTell(name="scribe-1", text="go", birth=Birth(role="scribe", owner="ticket:2")))
    w.cards.create(Learn("lead", Learning(among="all")))
    assert w.cards.create(Learn("scribe", Learning(among="all"))).learns == "scribe"


def test_without_an_own_board_no_card_and_no_assignment_is_born(world):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    write_agent(folder, "lead", FILE, PERSONA)
    world.registry.adopt(["lead"], "agent")
    world.assignments.tell(AssignmentTell(name="lead-1", text="go", birth=Birth(role="lead", owner="ticket:1")))
    world.define("a", SELF.replace("self = true\n", ""))
    before = len(world.assignments.list().assignments)
    e = refusal(lambda: world.cards.create(Learn("lead", Learning(among="all"))))
    assert (e.kind, e.code) == (Kind.REFUSED, "NO_SELF_BOARD") and "self = true" in e.why
    assert world.cards.list().cards == [] and len(world.assignments.list().assignments) == before


def test_only_the_director_makes_an_agent_learn(learnable):
    w = learnable
    e = refusal(lambda: w.cards.create(Learn("lead", Learning(among="all")), Caller("session", w.played.session)))
    assert (e.kind, e.code) == (Kind.REFUSED, "DIRECTOR")
    assert w.cards.list().cards == []


def test_an_unknown_agent_or_nothing_to_read_is_refused_as_agent_says(learnable):
    w = learnable
    e = refusal(lambda: w.cards.create(Learn("ghost", Learning())))
    assert (e.kind, e.code) == (Kind.NOT_FOUND, "UNKNOWN")
    write_agent(w.folder.parent / "agents", "scribe", FILE, PERSONA)
    w.registry.adopt(["scribe"], "agent")
    e = refusal(lambda: w.cards.create(Learn("scribe", Learning(among="all"))))
    assert (e.kind, e.code) == (Kind.REFUSED, "NOTHING")
    assert w.cards.list().cards == []


def test_a_title_is_clipped_to_a_line(learnable):
    w = learnable
    write_agent(w.folder.parent / "agents", "lead", FILE, PERSONA.replace("Ravel", "R" * 200))
    assert len(w.cards.create(Learn("lead", Learning(among="all"))).title) <= TITLE_MAX


def test_a_board_s_cards_show_the_agent_each_one_makes_learn(learnable):
    w = learnable
    learning = w.cards.create(Learn("lead", Learning(among="all")))
    plain = w.cards.create(NewCard(title="À la main", board="own"))
    on = {
        c.card.id: (c.card.learns, c.card.learns_name)
        for col in w.cards.reads.on_board("own").columns
        for st in col.states
        for c in st.cards
    }
    assert on == {learning.id: ("lead", "Ravel"), plain.id: ("", "")}
    listed = {c.id: (c.learns, c.learns_name) for c in w.cards.list(board="own").cards}
    assert listed == on
    assert w.lock_free()


def test_a_learning_is_a_request_from_its_agent(learnable):
    w = learnable
    card = w.cards.create(Learn("lead", Learning(among="all")))
    assert (card.asked_from, card.asked_from_name) == ("agent:lead", "Ravel")
    created = w.journal.last([f"card:{card.id}"], ["created"])[f"card:{card.id}"]
    assert created.data["asked_from"] == "agent:lead"
    assert [c.id for c in w.cards.list(asked_from="agent:lead", open=True).cards] == [card.id]
