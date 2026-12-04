"""The tuning of a card (card 353): a card of a type that exposes it is created with a harness, a model and an effort, which take the
file of the agent's place for that card alone. Applied once, where the handler's assignment is born, so every later launch keeps it.
Through the interface, on an in-memory ledger."""

import pytest

from debussy.agent import Delegation, Tuning
from debussy.card import NewCard, Split, SubCard
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError

BOARD = """
[board]
name = "Missions"

[[types]]
id = "work"
handler = { agents = "lead", tunable = true }

[[types]]
id = "plain"
handler = "lead"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"
"""
FILE = 'instructions = "Tu mènes."\nmodel = "opus"\neffort = "high"\n'


@pytest.fixture
def lead(world):
    world.define("ms", BOARD)
    path = world.folder.parent / "agents" / "lead.toml"
    path.write_text(FILE)
    return path


def make(world, tuning=None, type="work", title="Une carte"):
    return world.cards.create(NewCard(title=title, board="ms", type=type, tuning=tuning)).id


def handler(world, card):
    return world.assignments.owned(f"card:{card}").assignments[0]


def launch_kit(world, card):
    """The kit of the handler's next launch, worked out as Session asks it at each launch."""
    h = handler(world, card)
    return world.assignments.terms(h.key, h.role).kit


def code(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind.name, e.value.code


@pytest.mark.proves("353:C6")
def test_a_card_created_with_a_model_and_an_effort_has_a_handler_that_works_with_them(world, lead):
    card = make(world, Tuning(model="sonnet", effort="low"))
    h = handler(world, card)
    assert (h.model, h.effort) == ("sonnet", "low")
    run = world.sessions.get(h.name).session
    assert (run.model, run.effort) == ("sonnet", "low")
    kit = launch_kit(world, card)
    assert (kit.model, kit.effort) == ("sonnet", "low")
    assert world.cards.get(str(card)).card.tuning == Tuning(model="sonnet", effort="low")


def test_what_the_card_does_not_choose_stays_the_agent_s(world, lead):
    card = make(world, Tuning(effort="low"))
    assert (launch_kit(world, card).model, launch_kit(world, card).effort) == ("opus", "low")
    lead.write_text('instructions = "Tu mènes."\n')  # no model in the file, none chosen: the instance's
    other = make(world, Tuning(effort="max"), title="Autre")
    assert launch_kit(world, other).model == ""


def test_a_card_with_no_tuning_keeps_the_agent_as_it_was(world, lead):
    card = make(world)
    assert (launch_kit(world, card).model, launch_kit(world, card).effort) == ("opus", "high")
    assert world.cards.get(str(card)).card.tuning is None


@pytest.mark.proves("353:C8")
def test_a_type_that_does_not_expose_the_tuning_refuses_one_and_no_card_is_made(world, lead):
    assert code(lambda: make(world, Tuning(model="sonnet"), type="plain")) == ("INVALID", "NOT_TUNABLE")
    assert world.cards.list(board="ms").cards == []


@pytest.mark.proves("353:C10")
def test_the_agent_s_file_changed_after_the_creation_changes_neither_the_next_launch_nor_a_rebirth(world, lead):
    card = make(world, Tuning(model="sonnet", effort="low"))
    lead.write_text('instructions = "Tu mènes."\nmodel = "haiku"\neffort = "max"\n')
    kit = launch_kit(world, card)
    assert (kit.model, kit.effort) == ("sonnet", "low")  # a launch works the kit out again, from the agent the assignment keeps


def test_a_tuning_makes_no_version_of_the_agent(world, lead):
    make(world)
    make(world, Tuning(model="haiku", effort="max"), title="Réglée")
    assert [v.number for v in world.assignments.agent("lead").versions] == [1]


@pytest.mark.proves("353:C12")
def test_a_delegation_of_the_handler_and_the_sub_cards_of_a_split_take_their_own_agent_s_setting(world, lead):
    (world.folder.parent / "agents" / "satie.toml").write_text('model = "haiku"\n')
    card = make(world, Tuning(model="sonnet", effort="low"))
    world.assignments.delegate(Delegation(to="satie", text="Relis."), Caller("session", handler(world, card).current.id))
    [delegated] = world.assignments.owned(handler(world, card).key).assignments
    assert (delegated.model, delegated.effort) == ("haiku", "")
    made = world.cards.split(str(card), Split(cards=[SubCard(title="A", type="work"), SubCard(title="B", type="work")]))
    for sub in made:
        assert world.cards.get(str(sub.id)).card.tuning is None
        assert (handler(world, sub.id).model, handler(world, sub.id).effort) == ("opus", "high")
