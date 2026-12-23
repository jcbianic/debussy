"""The conversations of the instance in one read (card 205, T4a): `Keeper.conversations`, the Director's with any agent, the working
boards' with their steward and recruits, and the Instance Steward's own subjects and discussions. Open ones, and
those closed for less than 7 days."""

import pytest

from conftest import write_agent
from debussy.agent import AssignmentTell, Birth, Conversation
from debussy.kernel.caller import DIRECTOR, director, engine
from debussy.kernel.instance import FILE, read
from debussy.kernel.settings import Settings
from debussy.session import Start, Tell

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
    world.assignments.tell(Conversation(agent="lead", text="Bonjour"), DIRECTOR)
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


def test_a_conversation_closed_for_less_than_seven_days_stays_and_an_older_one_goes(world, keeper):
    recent = world.assignments.tell(Conversation(agent="lead", text="Récent"), DIRECTOR)
    old = world.assignments.tell(Conversation(agent="lead", text="Ancien", new=True), DIRECTOR)
    closed_at(world, recent, "2026-11-21T12:00:00Z")
    closed_at(world, old, "2026-11-19T11:00:00Z")
    assert kinds(keeper) == [("talk", "talk-lead")]


def test_bare_there_are_the_boards_and_the_director_s_conversations_alone(world):
    world.define("b", TEAM)
    world.assignments.tell(Conversation(agent="lead", text="Bonjour"), DIRECTOR)
    world.boards.talk("b", "dev", "Où en est-on ?", DIRECTOR)
    assert sorted(c.kind for c in world.instance.conversations().conversations) == ["recruit", "talk"]


def start(world, name, caller=DIRECTOR, **options):
    return world.sessions.tell(Tell(name=name, text="Vas-y", start=Start(cwd="/w", **options)), caller)


def direct(keeper, caller=DIRECTOR):
    return [s.name for s in keeper.conversations(caller).direct]


def test_the_sessions_a_director_started_with_nothing_above_come_with_the_conversations(world, keeper):
    start(world, "demo")
    start(world, "below", owner="session:demo")
    start(world, "carded", owner="ticket:12")
    start(world, "engine", engine("sweep"))
    world.assignments.tell(Conversation(agent="lead", text="Bonjour"), DIRECTOR)
    keeper.start("Un sujet.")
    assert direct(keeper) == ["demo"]


def test_a_failed_or_archived_direct_session_stays_seven_days_and_one_at_work_stays_however_old(world, keeper):
    world.at = "2026-11-19T11:00:00Z"
    old, _busy = start(world, "old"), start(world, "busy")
    world.agent.finish(old.run, error=True)
    world.sessions.sweep()
    world.at = "2026-11-26T12:00:00Z"
    failed, closed = start(world, "failed"), start(world, "closed")
    world.agent.finish(failed.run, error=True)
    world.agent.finish(closed.run, result="Fini.")
    world.sessions.sweep()
    world.sessions.archive("closed")
    world.at = NOW
    found = {s.name: (s.status, s.archived) for s in keeper.conversations().direct}
    assert found == {"busy": ("running", False), "failed": ("failed", False), "closed": ("done", True)}


def test_a_named_director_reads_their_own_direct_sessions_and_the_shared_ones(world, keeper):
    start(world, "shared")
    start(world, "alice", director("alice"))
    start(world, "bob", director("bob"))
    assert sorted(direct(keeper, director("alice"))) == ["alice", "shared"]
    assert sorted(direct(keeper)) == ["alice", "bob", "shared"]
