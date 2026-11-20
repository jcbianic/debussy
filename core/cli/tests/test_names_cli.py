"""The CLI shows an id with its name beside it wherever it shows a board or an agent (ADR 0073): the id is what the next command takes, the
name what a person reads. A name that is the id says nothing more, and is not repeated. Renaming changes the name alone."""

import json

from debussy.agent import AssignmentTell, Birth
from debussy.card import NewCard
from debussy_cli.common import named

BOARD = (
    '[board]\nname = "Atelier"\nmaster = "ravel"\n[[states]]\nid = "todo"\n[[types]]\nid = "carte"\norchestrator = "lucie"\n'
    '[watch]\nmaster = "faure"\nstalled = "30m"\n'
)


def persona(world, id, name):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / f"{id}.toml").write_text(f'[persona]\nname = "{name}"\n')


def test_a_name_is_shown_beside_an_id_unless_it_is_the_id():
    assert named("k7m2qx", "Atelier") == "k7m2qx « Atelier »"
    assert named("lead", "lead") == "lead" and named("lead", "") == "lead"


def test_a_card_lists_and_shows_its_board_by_id_and_name(world, cli):
    world.define("k7m2qx", BOARD)
    world.cards.create(NewCard(title="Le tableau", board="k7m2qx"))
    assert "k7m2qx « Atelier »" in cli("card", "list").output
    assert "board k7m2qx « Atelier »" in cli("card", "show", "--id", "1").output


def test_renaming_a_board_changes_what_the_cli_reads_and_not_the_id(world, cli):
    world.define("k7m2qx", BOARD)
    world.cards.create(NewCard(title="Le tableau", board="k7m2qx"))
    world.define("k7m2qx", BOARD.replace("Atelier", "Studio"))
    card = json.loads(cli("card", "show", "--id", "1", "--json").output)
    assert (card["card"]["board"], card["card"]["board_name"]) == ("k7m2qx", "Studio")
    assert "board k7m2qx « Studio »" in cli("card", "show", "--id", "1").output


def test_an_assignment_lists_and_shows_its_agent_by_id_and_name(world, cli):
    persona(world, "lead", "Lena")
    world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=Birth(role="lead", owner="ticket:7")))
    assert "lead « Lena »" in cli("assignment", "list").output
    assert "role lead « Lena »" in cli("assignment", "show", "--name", "lead-7").output
    persona(world, "lead", "Léa")
    assert "role lead « Léa »" in cli("assignment", "show", "--name", "lead-7").output
    assert json.loads(cli("assignment", "list", "--json").output)["assignments"][0]["role"] == "lead"


def test_a_board_shows_the_agents_of_its_posts_by_id_and_name(world, cli):
    persona(world, "faure", "Fauré")
    world.define("k7m2qx", BOARD)
    shown = cli("board", "show", "--id", "k7m2qx").output
    assert "watch: faure « Fauré »" in shown and "orchestrator: each card is given one, its agent drawn among lucie (" in shown
