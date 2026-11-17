"""The description of a type of artifact (card 27): what a board says an artifact must hold, read from its file, told to the
orchestrator where it needs it (a demand, a refused entry, `board show --card-type`) and shown by `card show`. Through the grammar,
`prompts` and `Cards`, on an in-memory ledger."""

import pytest

from debussy.board import grammar, prompts
from debussy.card import Ask, NewCard
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind

FRAMING = "Le problème, le changement proposé, ce qui montrera qu'il est fait."
BOARD = f"""
[board]
name = "Décrit"

[[types]]
id = "work"
orchestrator = "card-orchestrator"
[[types.artifacts]]
id = "framing"
label = "Le cadrage"
description = "{FRAMING}"
[[types.artifacts]]
id = "plain"
label = "Sans mot"
[[types.artifacts]]
id = "proto"
label = "Le prototype"
description = "Une page."

[[states]]
id = "framing"

[[states]]
id = "build"
from = ["framing"]
when = [{{ artifact = "framing" }}, {{ demanded = true }}]
demandable = ["framing", "plain", "proto"]

[agents.card-orchestrator]
model = "sonnet"
instructions = "Fais avancer la carte."
"""
ORCHESTRATOR = Caller("session", "id-0001")


def parse(artifacts: str):
    text = f'[board]\nname = "B"\n[[states]]\nid = "todo"\n[[types]]\nid = "t"\n[[types.artifacts]]\nid = "x"\n{artifacts}'
    return grammar.parse(text).cards.types[0]


def refused(artifacts: str) -> str:
    with pytest.raises(DomainError) as e:
        parse(artifacts)
    assert e.value.kind == Kind.INVALID
    return e.value.why


def test_a_description_is_read_and_defaults_to_nothing():
    assert parse('description = "  Une page.  "\n').artifacts[0].description == "Une page."
    assert parse("").artifacts[0].description == ""
    assert parse('description = """\nDeux\nlignes.\n"""\n').artifacts[0].description == "Deux\nlignes."


def test_a_description_out_of_bounds_or_not_a_text_is_refused_in_french():
    why = refused(f'description = "{"x" * 601}"\n')
    assert "types[0].artifacts[0].description" in why and "600 caractères au plus" in why
    assert parse(f'description = "{"x" * 600}"\n').artifacts[0].description == "x" * 600
    assert "un texte est attendu" in refused("description = 3\n")


def test_a_description_is_said_under_its_artifact_and_nothing_under_one_without():
    t = grammar.parse(BOARD).cards.types[0]
    text = prompts.card_type(t)
    assert f"`framing` Le cadrage\n  {FRAMING}\n- `plain` Sans mot\n- `proto` Le prototype\n  Une page." in text


@pytest.fixture
def world_(world):
    world.define("dec", BOARD)
    return world


def new(w):
    return str(w.cards.create(NewCard(title="Une carte", board="dec")).id)


def test_a_demand_tells_the_orchestrator_the_description_and_the_journal_keeps_it(world_):
    c = new(world_)
    w = world_.cards.demand(c, Ask(required=["framing"], optional=["proto", "plain"]))
    told = world_.sessions.get("card-1").messages[-1].body
    for text in (w.entry.text, told):
        assert "« Le cadrage » (obligatoire), « Le prototype » (facultatif), « Sans mot » (facultatif)" in text
        assert f"« Le cadrage » : {FRAMING}" in text and "« Le prototype » : Une page." in text
        assert "« Sans mot » :" not in text


def test_a_demand_of_types_without_description_says_what_it_always_said(world_):
    c = new(world_)
    w = world_.cards.demand(c, Ask(optional=["plain"]))
    assert w.entry.text == "pour « build » : « Sans mot » (facultatif)"


def test_a_refused_entry_says_what_the_missing_artifact_must_hold(world_):
    c = new(world_)
    with pytest.raises(DomainError) as e:
        world_.cards.set_state(c, "build")
    assert e.value.kind == Kind.REFUSED and e.value.code == "CONDITION"
    assert e.value.why == f"pour entrer dans build, il faut un artefact « Le cadrage »\n« Le cadrage » : {FRAMING}"


def test_a_refused_entry_for_a_demand_says_what_each_missing_artifact_must_hold(world_, tmp_path):
    c = new(world_)
    f = tmp_path / "framing.txt"
    f.write_text("x")
    world_.cards.deposit(c, "framing", f, ORCHESTRATOR)
    world_.cards.demand(c, Ask(required=["proto"]))
    with pytest.raises(DomainError) as e:
        world_.cards.set_state(c, "build")
    assert e.value.why == "pour entrer dans build, il faut les artefacts demandés : « Le prototype »\n« Le prototype » : Une page."


def test_card_show_carries_the_description_on_the_shelf_and_in_the_demands(world_):
    c = new(world_)
    world_.cards.demand(c, Ask(required=["framing"], optional=["plain"]))
    d = world_.cards.get(c)
    shelves = {t.type: t.description for g in d.groups for t in g.types}
    assert shelves.get("framing") == FRAMING and shelves.get("plain") == ""
    assert {x.type: x.description for x in d.demands} == {"framing": FRAMING, "plain": ""}


def test_a_skill_is_the_recipe_of_a_type_read_from_its_file_and_told_under_its_artifact():
    assert parse('skill = "demo"\n').artifacts[0].skill == "demo"
    assert parse("").artifacts[0].skill == ""
    assert "skill" in refused("skill = 3\n") or "mot" in refused("skill = 3\n")
    board = BOARD.replace('description = "Une page."', 'description = "Une page."\nskill = "page"')
    text = prompts.card_type(grammar.parse(board).cards.types[0])
    assert "Une page.\n  Recette : charge le skill `page` avant de le produire et de le déposer" in text
    assert "`plain` Sans mot\n- `proto`" in text  # a type with no skill says nothing of one
