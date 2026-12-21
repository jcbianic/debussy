"""The workflow in words (card 530, `board show --workflow`): under each state what it produces and who is declared there, after each verdict
whose hand it is, the demand, and each type's handler. The birth briefs do not say any of it (ADR 0079, D8 ter)."""

import pytest

from conftest import write_agent
from debussy.board import grammar, prompts

BOARD = """
[board]
name = "Livraison"
recruits = ["d7tkfy"]

[[types]]
id = "work"
label = "work"
handler = "e3vfdd"
states = ["framing", "plan", "validation", "landing"]

[[types.artifacts]]
id = "build-plan"
label = "Le plan de construction"

[[types.artifacts]]
id = "prototype"
label = "Le prototype"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["build-plan"]
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser", note = true }]

[[states]]
id = "framing"

[[states]]
id = "plan"
from = ["framing"]
when = [{ decision = "framing" }, { demanded = true }]
demandable = ["prototype"]
produces = ["build-plan"]
recruits = ["d7tkfy"]

[[states]]
id = "validation"
from = ["plan"]

[[states]]
id = "landing"
from = ["validation"]
steward = "d2sxs8"
"""

BARE = """
[board]
name = "Nu"

[[types]]
id = "work"
label = "work"
states = ["todo", "done"]

[[states]]
id = "todo"

[[states]]
id = "done"
from = ["todo"]
"""


def named(world):
    folder = world.folder.parent / "agents"
    write_agent(folder, "e3vfdd", "", 'name = "Bach"\n')
    write_agent(folder, "d7tkfy", "", 'name = "Farrenc"\n')
    write_agent(folder, "d2sxs8", "", 'name = "Schubert"\n')


@pytest.mark.proves("530:C2")
def test_the_workflow_says_under_each_state_what_is_produced_and_who_is_declared(world):
    named(world)
    world.define("b", BOARD)
    text = world.boards.workflow("b").text
    plan = text.split("- `plan` ")[1].split("\n- `")[0]
    assert "\n  on y produit : « Le plan de construction »\n  y interviennent (déclarés) : Farrenc (d7tkfy)" in plan
    assert "  on y produit : aucune pièce déclarée\n  y interviennent (déclarés) : personne" in text.split("- `validation` ")[1]
    assert "y interviennent (déclarés) : Schubert (d2sxs8, stage steward)" in text.split("- `landing` ")[1]


@pytest.mark.proves("530:C2")
def test_the_workflow_names_each_type_s_handler_and_marks_the_director_s_verdict_and_the_demand(world):
    named(world)
    world.define("b", BOARD)
    text = world.boards.workflow("b").text
    assert "- `work` work, handler Bach (e3vfdd) : framing → plan → validation → landing" in text
    assert "une décision verte « Verdict de cadrage » (verdict du Directeur) ; à la demande : « Le prototype »" in text
    assert "il faut une décision verte « Verdict de cadrage » (verdict du Directeur) ; à la demande" in text


@pytest.mark.proves("530:C5")
def test_a_board_without_the_keys_says_its_workflow_as_before(world):
    world.define("b", BARE)
    assert world.boards.workflow("b").text == (
        "## Le board « Nu » (`b`)\n"
        "\n"
        "Ses états, dans l'ordre :\n"
        "- `todo` todo (une carte y naît)\n"
        "- `done` done ; depuis todo\n"
        "\n"
        "Ses types de carte (le premier est celui d'une carte qui n'en nomme pas ; le cadrage peut en changer) :\n"
        "- `work` work : todo → done"
    )


def test_the_birth_briefs_say_nothing_of_what_a_state_declares():
    plain = BOARD.replace('produces = ["build-plan"]\nrecruits = ["d7tkfy"]\n', "")
    a, b = grammar.parse(BOARD), grammar.parse(plain)
    assert prompts.brief("b", a) == prompts.brief("b", b)
    assert prompts.stage("b", a, "plan") == prompts.stage("b", b, "plan")


@pytest.mark.proves("583:C3")
def test_the_workflow_says_a_state_relieves_its_steward_every_n_cards_and_a_state_without_the_setting_says_nothing(world):
    named(world)
    world.define("b", BOARD.replace('steward = "d2sxs8"\n', 'steward = "d2sxs8"\nsteward_relieve_after = 5\n'))
    text = world.boards.workflow("b").text
    assert "le board le relève toutes les 5 cartes entrées, au repos" in text.split("- `landing` ")[1].split("\n- `")[0]
    world.define("c", BOARD)
    assert "relève" not in world.boards.workflow("c").text


@pytest.mark.proves("583:C3")
def test_the_workflow_says_a_state_relieves_its_steward_at_each_card_when_n_is_one(world):
    named(world)
    world.define("b", BOARD.replace('steward = "d2sxs8"\n', 'steward = "d2sxs8"\nsteward_relieve_after = 1\n'))
    landing = world.boards.workflow("b").text.split("- `landing` ")[1].split("\n- `")[0]
    assert "le board le relève à chaque carte entrée, au repos" in landing and "toutes les" not in landing
