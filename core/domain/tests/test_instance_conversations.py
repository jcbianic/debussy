"""The conversations of the instance in one read (card 205, T4a): `Keeper.conversations`, the Director's with any agent, the working
boards' with their steward and recruits, and the Instance Steward's own subjects and discussions, but not its commits. Open ones, and
those closed for less than 7 days."""

import pytest

from conftest import write_agent
from debussy.agent import AssignmentTell, Birth
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.instance import FILE, read
from debussy.kernel.settings import Settings

TOML = '[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\nproduct = "acme/app"\n'
TEAM = (
    '[board]\nname = "Deux"\ndescription = "Le board des tests."\nrecruits = ["dev"]\n'
    '[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = ["todo"]\n'
    '[[types]]\nid = "carte"\nhandler = { agents = "lead", brief = "BRIEF" }\n'
)
NOW = "2026-11-27T12:00:00Z"


@pytest.fixture
def keeper(world, tmp_path):
    agents = world.folder.parent / "agents"
    agents.mkdir(exist_ok=True)
    write_agent(agents, "lead", 'instructions = "Tu mènes."\n', persona='name = "Léa"\n')
    (agents / "dev.toml").write_text('instructions = "Tu codes."\n')
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / FILE).write_text(TOML)
    world.at = NOW
    return world.keeper(Settings(home=None, runtime=tmp_path / "state", instance=read(folder)))


def kinds(keeper):
    return sorted((c.kind, c.assignment.name) for c in keeper.conversations().conversations)


def closed_at(world, told, at):
    """The conversation `told` started, its run ended, archived when the world's clock said `at`."""
    world.agent.finish(told.run, result="Fini.")
    world.sessions.sweep()
    world.at = at
    world.assignments.archive(told.name)
    world.at = NOW


def test_the_director_s_conversations_the_boards_and_the_steward_s_own_come_in_one_read(world, keeper):
    world.define("b", TEAM)
    world.assignments.converse("lead", "Bonjour", DIRECTOR)
    world.assignments.tell(AssignmentTell(name="steward-b", text="x", birth=Birth(role="lead", owner="board:b", thread="steward")))
    world.boards.talk("b", "dev", "Où en est-on ?", DIRECTOR)
    subject = keeper.start("Un sujet.")
    keeper.discuss("lead", "Parlons-en.")
    assert kinds(keeper) == [
        ("about", "agent-lead"),
        ("instance", subject.name),
        ("recruit", "talk-b-dev"),
        ("steward", "steward-b"),
        ("talk", "talk-lead"),
    ]


def test_each_conversation_says_where_it_is_held_and_what_it_is_about(world, keeper):
    world.define("b", TEAM)
    world.boards.talk("b", "dev", "Où en est-on ?", DIRECTOR)
    keeper.discuss("lead", "Parlons-en.")
    found = {c.kind: c for c in keeper.conversations().conversations}
    assert (found["recruit"].board, found["recruit"].board_name) == ("b", "Deux")
    assert (found["about"].about, found["about"].about_name, found["about"].board) == ("lead", "Léa", "")
    assert all(c.assignment.hand.who for c in found.values())


def test_a_commit_the_steward_is_asked_for_is_not_a_conversation(world, keeper):
    subject = keeper.start("Un sujet.")
    keeper.commit("lead", "agents/lead.toml", "Instructions de Léa")
    assert kinds(keeper) == [("instance", subject.name)]


def test_a_conversation_closed_for_less_than_seven_days_stays_and_an_older_one_goes(world, keeper):
    recent = world.assignments.converse("lead", "Récent", DIRECTOR)
    old = world.assignments.converse("lead", "Ancien", DIRECTOR, new=True)
    closed_at(world, recent, "2026-11-21T12:00:00Z")  # 6 days
    closed_at(world, old, "2026-11-19T11:00:00Z")  # 8 days
    assert kinds(keeper) == [("talk", "talk-lead")]


def test_bare_there_are_the_boards_and_the_director_s_conversations_alone(world):
    world.define("b", TEAM)
    world.assignments.converse("lead", "Bonjour", DIRECTOR)
    world.boards.talk("b", "dev", "Où en est-on ?", DIRECTOR)
    assert sorted(c.kind for c in world.instance.conversations().conversations) == ["recruit", "talk"]
