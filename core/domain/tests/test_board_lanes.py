"""The cycle of a board's lanes (ADR 0024, D3): the `lanes` section reads with the grammar of the cards' cycle, one step higher, and
`Boards.cycles(board).lanes` judges a lane on its facts as `.cards` judges a card. Through the interface, on an in-memory ledger."""

from dataclasses import replace
from pathlib import Path

import pytest

from debussy.board import grammar, prompts
from debussy.cycle import Cycles, Facts
from debussy.cycle import model as c
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Livraison"

[[types]]
id = "carte"
orchestrator = "card-orchestrator"

[[types.artifacts]]
id = "demo"

[[types.decisions]]
id = "validation"
on = ["demo"]
options = [{ id = "ok", label = "Valider", green = true }]

[[states]]
id = "building"

[[states]]
id = "validation"
when = { decision = "validation" }

[[states]]
id = "integrated"

[[states]]
id = "closed"
end = "failure"

[[lanes.states]]
id = "scope"
label = "Scope"

[[lanes.states]]
id = "building"
from = ["scope"]
when = { decision = "scope" }

[[lanes.states]]
id = "ready"
from = ["building"]
when = [{ cards = ["integrated", "closed"] }, { lanes = "landed" }]

[[lanes.states]]
id = "landed"
from = ["ready"]
end = "success"

[[lanes.types]]
id = "release"
label = "Release"
branch = "release"
wake = ["integrated", "closed"]
orchestrator = "chef-release"

[[lanes.types.artifacts]]
id = "scope"
label = "Le scope"

[[lanes.types.decisions]]
id = "scope"
label = "Validation du scope"
on = ["scope"]
by = "director"
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser", note = true }]

[[lanes.types.journal]]
id = "question"
by = "session"

[[lanes.types.journal]]
id = "answer"
by = "director"
answers = "question"

[[lanes.types]]
id = "feature"
states = ["scope", "building", "ready", "landed"]

[agents.chef-release]
function = "lane-master"
instructions = "Tu fais avancer une release."
"""


CARDS_ONLY = BOARD.split("[[lanes.states]]", 1)[0]  # the board without its lanes


def refusal(text: str, **kw) -> str:
    with pytest.raises(DomainError) as e:
        grammar.parse(text, **kw)
    assert e.value.kind is Kind.INVALID and e.value.code == "DEFINITION"
    return e.value.why


@pytest.fixture
def rules(world) -> Cycles:
    world.define("livraison", BOARD)
    rules: Cycles = world.boards.cycles("livraison")
    return rules


# ---- the grammar


def test_a_board_declares_the_cycle_of_its_lanes(world):
    x = grammar.parse(BOARD)
    assert [s.id for s in x.lanes.states] == ["scope", "building", "ready", "landed"] and x.lanes.start == "scope"
    assert x.lanes.outcome("landed") == "success"
    release, feature = x.lanes.types
    assert (release.branch, release.wake) == ("release", ("integrated", "closed")) and release.orchestrator is not None
    assert (release.orchestrator.function, release.orchestrator.agents) == ("lane-master", (("chef-release", 1),))  # its Lane Master
    assert [a.id for a in release.artifacts] == ["scope"] and [k.answers for k in release.journal] == ["", "question"]
    assert (feature.branch, feature.wake, feature.orchestrator) == (
        "lane",
        (),
        None,
    )  # a branch `lane/<id>` by default, woken by every state
    assert x.lanes.birth(feature) == "scope" and x.cards.types[0].branch == ""


def test_a_board_without_lanes_opens_none(world):
    world.define("livraison", CARDS_ONLY)
    lanes = world.boards.cycles("livraison").lanes
    assert lanes.states == []
    with pytest.raises(DomainError) as e:
        lanes.type()
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "NO_TYPE") and "lane" in e.value.why


def test_the_cycle_of_the_lanes_is_the_rules_of_the_lanes_and_the_cycle_of_the_cards_those_of_the_cards(rules):
    assert [s.id for s in rules.lanes.states] == ["scope", "building", "ready", "landed"] and rules.lanes.start == "scope"
    assert [s.id for s in rules.cards.states] == ["building", "validation", "integrated", "closed"]
    assert rules.lanes.states[2].when == (
        "toutes ses cartes à l'un de ces états : integrated, closed et toutes les lanes qui y atterrissent à l'un de ces états : landed"
    )


@pytest.mark.parametrize(
    ("old", "new", "at"),
    [
        ('wake = ["integrated", "closed"]', 'wake = ["nowhere"]', "lanes.types[0].wake"),
        ('wake = ["integrated", "closed"]', "wake = []", "lanes.types[0].wake"),
        ('wake = ["integrated", "closed"]', 'wake = "integrated"', "lanes.types[0].wake"),
        ('branch = "release"', 'branch = "Release 1"', "lanes.types[0].branch"),
        ('branch = "release"', "branch = 4", "lanes.types[0].branch"),
        ('orchestrator = "chef-release"', 'orchestrator = { model = "opus" }', "lanes.types[0].orchestrator"),
        ('when = { decision = "scope" }', 'when = { decision = "validation" }', "lanes.states[1].when.decision"),  # a card's decision
        ('when = { decision = "scope" }', 'when = { artifact = "demo" }', "lanes.states[1].when.artifact"),  # a card's artifact
        ('{ cards = ["integrated", "closed"] }', '{ cards = ["landed"] }', "lanes.states[2].when[0].cards"),  # a lane's state
        ('{ cards = ["integrated", "closed"] }', "{ cards = [] }", "lanes.states[2].when[0].cards"),
        ('{ lanes = "landed" }', '{ lanes = "integrated" }', "lanes.states[2].when[1].lanes"),  # a card's state
        ('{ lanes = "landed" }', '{ lanes = "landed", cards = "closed" }', "lanes.states[2].when[1]"),
        ('end = "success"', 'end = "done"', "lanes.states[3].end"),
        ('end = "success"', "fold = true", "lanes.states[3].fold"),  # the console's: a lane has none
        ('from = ["scope"]', 'from = ["nowhere"]', "lanes.states[1].from"),
        ('states = ["scope", "building", "ready", "landed"]', 'states = ["scope", "elsewhere"]', "lanes.types[1].states"),
        ('id = "feature"', 'id = "release"', "lanes.types"),  # declared twice
    ],
)
def test_a_mistake_in_the_lanes_is_refused_with_its_place(old, new, at):
    assert BOARD.count(old) == 1
    assert at in refusal(BOARD.replace(old, new))


def test_an_optional_artifact_of_a_lane_type_cannot_be_asked_for_by_a_lane_state_or_a_decision():
    optional = BOARD.replace('id = "scope"\nlabel = "Le scope"', 'id = "scope"\nlabel = "Le scope"\noptional = true')
    assert "un artefact optionnel ne peut pas être exigé" in refusal(optional)  # the decision `scope` is taken on it
    entry = optional.replace('on = ["scope"]', "on = []").replace('when = { decision = "scope" }', 'when = { artifact = "scope" }')
    why = refusal(entry)
    assert "un artefact optionnel ne peut pas être exigé" in why and "lanes.states" in why
    assert grammar.parse(entry.replace("optional = true", "optional = false"))  # asked for, not optional: read


def test_the_lanes_section_is_closed_and_asks_for_states_and_a_type():
    assert "lanes.extra" in refusal(BOARD.replace("[[lanes.states]]", "[lanes]\nextra = 1\n\n[[lanes.states]]", 1))
    assert "lanes.types" in refusal(BOARD.split("[[lanes.types]]", 1)[0])  # states without a type: no implicit one, no lane could open
    assert "lanes.states" in refusal(CARDS_ONLY + '[[lanes.types]]\nid = "release"\n')  # a type without states


@pytest.mark.parametrize("key", ["wake", "branch"])
def test_wake_and_branch_belong_to_a_lane_and_are_refused_on_a_card_type(key):
    value = '["building"]' if key == "wake" else '"release"'
    text = BOARD.replace('orchestrator = "card-orchestrator"', f'orchestrator = "card-orchestrator"\n{key} = {value}')
    why = refusal(text)
    assert f"types[0].{key}" in why and "lane" in why


@pytest.mark.parametrize("word", ["cards", "lanes"])
def test_cards_and_lanes_conditions_belong_to_a_lane_and_are_refused_on_a_card_state(word):
    text = BOARD.replace('when = { decision = "validation" }', f'when = {{ {word} = "building" }}')
    why = refusal(text)
    assert "states[1].when" in why and "[[lanes.states]]" in why


def test_the_lanes_follow_the_cards_in_the_agents_they_put_at_their_posts():
    assert "lanes.types[0].orchestrator" in refusal(
        BOARD.replace("[agents.chef-release]", "[agents.autre]"),
        agents={"board-master": "board-master", "card-orchestrator": "orchestrator"},
    )
    other = BOARD.replace("[agents.chef-release]", "[agents.autre]")
    grammar.parse(
        other, agents={"board-master": "board-master", "card-orchestrator": "orchestrator", "chef-release": "lane-master"}
    )  # the instance declares it, a Lane Master
    assert "n'est pas de la fonction lane-master" in refusal(
        other, agents={"board-master": "board-master", "card-orchestrator": "orchestrator", "chef-release": "orchestrator"}
    )


def test_the_example_release_board_reads_whole(world):
    text = (Path(__file__).resolve().parents[3] / "docs" / "examples" / "release.toml").read_text()
    x = grammar.parse(text)
    assert [t.id for t in x.lanes.types] == ["release", "feature"] and x.lanes.start == "scope"
    assert x.lanes.types[0].branch == "release" and x.lanes.types[1].branch == "lane"
    world.define("release", text)


def test_the_session_that_writes_a_board_is_shown_the_lanes():
    prompt = prompts.author_prompt("livraison", "Livraison", "", "inst")
    assert "[[lanes.states]]" in prompt and "{ cards =" in prompt


# ---- the judgement of a lane


RELEASE = Facts(state="scope", type="release", deposits={"scope": 3})


def test_a_lane_enters_a_state_by_its_cycle_and_its_decision(rules):
    lanes = rules.lanes
    with pytest.raises(DomainError) as e:
        lanes.admit(RELEASE, "building")  # the scope is not decided yet
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "CONDITION") and "Validation du scope" in e.value.why
    lanes.admit(replace(RELEASE, decisions={"scope": ("go", 4)}), "building")
    with pytest.raises(DomainError) as e:
        lanes.admit(replace(RELEASE, decisions={"scope": ("go", 4)}), "landed")
    assert e.value.code == "FROM"


def test_a_lane_is_ready_when_all_its_cards_are_integrated_or_closed_and_the_lanes_that_land_in_it_have_landed(rules):
    building = Facts(state="building", type="release", cards=("integrated", "closed"), lanes=("landed",))
    rules.lanes.admit(building, "ready")
    for cards, lanes in [(("integrated", "building"), ("landed",)), (("integrated",), ("landed", "building")), (("validation",), ())]:
        with pytest.raises(DomainError) as e:
            rules.lanes.admit(replace(building, cards=cards, lanes=lanes), "ready")
        assert e.value.code == "CONDITION"


def test_a_lane_with_nothing_to_wait_for_is_ready(rules):
    rules.lanes.admit(Facts(state="building", type="release"), "ready")  # no card, no lane that lands in it: both conditions hold


def test_the_moves_of_a_lane_say_why_each_is_refused(rules):
    f = Facts(state="building", type="release", cards=("building",))
    moves = {x.state: x.refused for x in rules.lanes.moves(f)}
    assert set(moves) == {"scope", "ready", "landed"} and moves["scope"] == ""  # no `from`: back to the scope is allowed
    assert "toutes ses cartes" in moves["ready"] and "on n'entre dans landed que depuis ready" in moves["landed"]
    assert {x.state: x.refused for x in rules.lanes.moves(replace(f, cards=()))}["ready"] == ""


def test_the_decision_a_lane_awaits_is_that_of_its_type(rules):
    assert [x.id for x in rules.lanes.awaited(RELEASE)] == ["scope"]
    assert rules.lanes.awaited(replace(RELEASE, decisions={"scope": ("go", 4)})) == []
    assert rules.lanes.awaited(replace(RELEASE, deposits={})) == []  # nothing to decide on yet
    assert rules.lanes.awaited(Facts(state="scope", type="feature")) == []  # its type declares no decision


def test_a_condition_on_a_decision_concerns_only_the_type_that_declares_it(rules):
    rules.lanes.admit(Facts(state="scope", type="feature"), "building")  # a feature declares no « scope » decision: it holds


def test_a_lane_whose_type_the_board_no_longer_declares_moves_by_the_board_alone(rules):
    gone = Facts(state="scope", type="old")
    assert rules.lanes.type_of(gone).id == "" and rules.lanes.on_path(gone) is False
    rules.lanes.admit(gone, "building")  # carries nothing, so no decision is asked


def test_a_feature_goes_only_through_its_own_path(rules):
    feature = rules.lanes.type("feature")
    assert feature.states == ["scope", "building", "ready", "landed"] and feature.birth == "scope"
    assert (feature.branch, feature.wake) == ("lane", []) and rules.lanes.type("release").wake == ["integrated", "closed"]
    assert [t.id for t in rules.lanes.types] == ["release", "feature"]  # in order: the first is the default


def test_the_journal_of_a_lane_takes_the_kinds_of_its_type_and_its_questions_wait(rules):
    f = Facts(state="scope", type="release", lines=(c.Line(5, "question"),))
    assert [w.id for w in rules.lanes.waiting(f)] == [5]
    rules.lanes.allow_write(f, "answer", "director", to=5)
    with pytest.raises(DomainError) as e:
        rules.lanes.allow_write(f, "merge", "session")
    assert e.value.code == "KIND" and "lane" in e.value.why


def test_a_decision_is_taken_on_a_lane_as_on_a_card(rules):
    rules.lanes.allow(RELEASE, "scope", "go", "", director=True)
    with pytest.raises(DomainError) as e:
        rules.lanes.allow(RELEASE, "scope", "go", "", director=False)
    assert e.value.code == "DIRECTOR_ONLY"
    with pytest.raises(DomainError) as e:
        rules.lanes.allow(replace(RELEASE, deposits={}), "scope", "go", "", director=True)
    assert e.value.code == "NO_ARTIFACT"


def test_the_orchestrator_of_a_lane_is_its_types_role_briefed_with_the_lane_cycle(world, rules):
    o = world.boards.rules("livraison").lanes.orchestration("release")
    assert o is not None and o.role == "chef-release" and o.over is not None
    for said in (
        "Livraison",
        "`scope`",
        "`ready`",
        "toutes ses cartes",
        "Validation du scope",
        "`release/<id de la lane>`",
        "integrated, closed",
    ):
        assert said in o.brief
    assert (
        world.boards.rules("livraison").lanes.orchestration("feature") is None
    )  # a type without an orchestrator gives none: its lanes move by hand


def test_a_lane_orchestrator_the_board_does_not_declare_is_the_instances_the_core_declares_none(world):
    text = BOARD.replace('orchestrator = "chef-release"', 'orchestrator = "lane-orchestrator"').replace(
        "[agents.chef-release]", "[agents.x]"
    )
    world.define("livraison", text)
    o = world.boards.rules("livraison").lanes.orchestration("release")
    assert o is not None and o.role == "lane-orchestrator" and o.over is None
