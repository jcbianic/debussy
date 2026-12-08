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
when = { children = "ended" }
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
    return world.assignments.owned_by([f"card:{card}"])[f"card:{card}"].assignments[0]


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
def test_the_agent_s_file_changed_after_the_creation_does_not_change_the_next_launch(world, lead):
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
    world.assignments.tell(Delegation(to="satie", text="Relis."), Caller("session", handler(world, card).current.id))
    [delegated] = world.assignments.owned_by([handler(world, card).key])[handler(world, card).key].assignments
    assert (delegated.model, delegated.effort) == ("haiku", "")
    made = world.cards.split(str(card), Split(cards=[SubCard(title="A", type="work"), SubCard(title="B", type="work")]))
    for sub in made:
        assert world.cards.get(str(sub.id)).card.tuning is None
        assert (handler(world, sub.id).model, handler(world, sub.id).effort) == ("opus", "high")


WHY = "Mistral Vibe n'est pas connecté : sa clé manque."
RICH = 'instructions = "Tu mènes."\nmodel = "opus"\neffort = "high"\ndisallowed_tools = ["Bash(rm *)"]\nmcp = ["github"]\n'


@pytest.mark.proves("353:C7")
def test_a_harness_that_cannot_launch_is_refused_with_its_reason_and_no_card_is_made(world, lead):
    world.agent.unready("vibe", WHY)
    with pytest.raises(DomainError) as e:
        make(world, Tuning(harness="vibe"))
    assert (e.value.kind.name, e.value.code, WHY in str(e.value)) == ("REFUSED", "HARNESS", True)
    assert world.cards.list(board="ms").cards == []
    assert code(lambda: make(world, Tuning(harness="gpt"))) == ("INVALID", "BAD_TUNING")


@pytest.mark.proves("353:C9")
def test_a_harness_without_models_clears_the_model_and_the_effort_and_the_journal_says_what_it_does_not_hold(world, lead):
    lead.write_text(RICH)
    card = make(world, Tuning(harness="vibe", model="sonnet", effort="low"))
    h = handler(world, card)
    assert (h.model, h.effort) == ("", "")
    assert (launch_kit(world, card).model, launch_kit(world, card).effort) == ("", "")
    assert world.cards.get(str(card)).card.tuning == Tuning(harness="vibe")  # what is kept is what holds
    line = next(e.text for e in world.cards.get(str(card)).journal if "non tenu" in e.text)
    assert line.startswith("⚠ non tenu par Mistral Vibe :") and "Bash(rm *)" in line and "github" in line


def test_a_harness_that_holds_all_writes_no_such_line(world, lead):
    card = make(world, Tuning(model="sonnet"))
    assert not [e for e in world.cards.get(str(card)).journal if "non tenu" in e.text]


def test_the_form_reads_the_defaults_and_where_each_comes_from_and_a_choice_what_is_cleared_and_not_held(world, lead):
    lead.write_text(RICH)
    free = world.cards.tuning("ms", "work")
    assert (free.harness, free.harness_from, free.model, free.model_from, free.effort, free.effort_from) == (
        "claude", "instance", "opus", "agent", "high", "agent")  # fmt: skip
    assert [(h.harness, h.models, h.why) for h in free.harnesses] == [("claude", True, ""), ("vibe", False, "")]
    chosen = world.assignments.tuning("lead", Tuning(harness="vibe", model="sonnet"))
    assert (chosen.harness, chosen.harness_from, chosen.model, chosen.model_from) == ("vibe", "asked", "", "harness")
    assert [(k.key, k.value) for k in chosen.cleared] == [("model", "sonnet"), ("effort", "high")]
    assert [(u.kind, u.name) for u in chosen.unheld] == [("pattern", "Bash(rm *)"), ("connector", "github"), ("relief", "")]
    assert world.assignments.tuning("lead", Tuning(model="haiku")).model_from == "asked"


def test_the_form_reads_what_a_harness_chosen_does_not_hold_of_the_agent_that_takes_the_card(world, lead):
    lead.write_text(RICH)
    vibe = world.cards.tuning("ms", "work", "vibe")
    assert (vibe.harness, vibe.harness_from) == ("vibe", "asked")
    assert [(u.kind, u.name) for u in vibe.unheld] == [("pattern", "Bash(rm *)"), ("connector", "github"), ("relief", "")]
    assert world.cards.tuning("ms", "work", "claude").unheld == []


def test_the_form_says_whether_the_agent_has_a_file_which_is_what_its_defaults_are_called(world, lead):
    assert world.cards.tuning("ms", "work").agent_file is True
    lead.unlink()
    free = world.cards.tuning("ms", "work")
    assert (free.agent_file, free.model_from) == (False, "instance")


@pytest.mark.proves("353:C11")
def test_the_page_of_a_card_carries_the_tuning_it_runs_with_and_where_each_comes_from_even_before_any_session(world, lead):
    asked = world.cards.get(str(make(world, Tuning(model="sonnet")))).tuned
    assert (asked.harness, asked.model, asked.model_from, asked.effort, asked.effort_from) == ("claude", "sonnet", "asked", "high", "agent")
    plain = world.cards.get(str(make(world))).tuned
    assert (plain.model, plain.model_from, plain.agent_file) == ("opus", "agent", True)
    vibe = world.cards.get(str(make(world, Tuning(harness="vibe")))).tuned
    assert (vibe.harness, vibe.harness_from, [h.models for h in vibe.harnesses if h.harness == "vibe"]) == ("vibe", "asked", [False])


def test_the_page_of_a_card_carries_no_tuning_when_its_type_offers_none(world, lead):
    assert world.cards.get(str(make(world, type="plain"))).tuned is None


def test_the_page_of_a_card_still_reads_when_its_harness_has_since_stopped_launching(world, lead):
    card = make(world, Tuning(harness="vibe"))
    world.agent.unready("vibe", WHY)
    assert world.cards.get(str(card)).tuned.harness == "vibe"


def test_the_form_of_a_type_that_does_not_offer_the_tuning_is_refused(world, lead):
    assert code(lambda: world.cards.tuning("ms", "plain")) == ("INVALID", "NOT_TUNABLE")


def test_a_tuning_to_a_harness_without_plugins_writes_the_plugin_in_the_journal_s_warning(world, lead):
    lead.write_text('instructions = "x"\nskills = ["impeccable"]\n')
    (world.folder.parent / "library.toml").write_text(
        '[[plugin]]\nname = "impeccable"\nsource = "acme/skills"\npath = "plugin"\nversion = "abc1234"\n'
    )
    card = make(world, Tuning(harness="vibe"))
    line = next(e.text for e in world.cards.get(str(card)).journal if "non tenu" in e.text)
    assert line.startswith("⚠ non tenu par Mistral Vibe :") and "plugin impeccable" in line
