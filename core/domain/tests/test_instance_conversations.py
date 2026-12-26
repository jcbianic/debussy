"""The conversations of the instance in one read (card 205, T4a): `Keeper.conversations`, the Director's with any agent, the working
boards' with their steward and recruits, and the Instance Steward's own subjects and discussions. Open ones, and
those closed for less than 7 days. And how many wait for the Director (`Keeper.conversation_counts`)."""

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
    world.boards.recruits.talk("b", "dev", "Où en est-on ?", DIRECTOR)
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
    world.boards.recruits.talk("b", "dev", "Où en est-on ?", DIRECTOR)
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
    world.boards.recruits.talk("b", "dev", "Où en est-on ?", DIRECTOR)
    assert sorted(c.kind for c in world.instance.conversations().conversations) == ["recruit", "talk"]


def test_those_that_wait_for_the_director_are_counted_wherever_they_are_held(world, keeper):
    world.define("b", TEAM)
    assert keeper.conversation_counts().director == 0
    talk = world.assignments.tell(Conversation(agent="lead", text="Bonjour"), DIRECTOR)
    recruit = world.boards.recruits.talk("b", "dev", "Où en est-on ?", DIRECTOR)
    keeper.start("Un sujet.")
    assert keeper.conversation_counts().director == 0, "each agent is at it"
    for told in (talk, recruit):
        world.agent.finish(told.run, result="Voilà.")
    world.sessions.sweep()
    assert keeper.conversation_counts().director == 2, "those whose agent answered, not the subject still at work"
    assert [c.assignment.hand.who for c in keeper.conversations().conversations].count("director") == 2
    world.assignments.archive(talk.name)
    assert keeper.conversation_counts().director == 1, "one closed waits for no one"


def test_no_closed_conversation_is_read_to_count_those_that_wait(world, keeper, monkeypatch):
    """An instance closes hundreds, and every page says the count."""
    world.define("b", TEAM)
    talk, recruit = (
        world.assignments.tell(Conversation(agent="lead", text="Bonjour"), DIRECTOR),
        world.boards.recruits.talk("b", "dev", "Où ?", DIRECTOR),
    )
    subject = keeper.start("Un sujet.")
    for told in (talk, recruit, subject):
        closed_at(world, told, NOW)
    read: list[str] = []

    def noted(verb):
        ask = getattr(world.assignments, verb)

        def noting(*args, **options):
            said = ask(*args, **options)
            read.extend(a.name for owned in (said.values() if isinstance(said, dict) else [said]) for a in owned.assignments)
            return said

        monkeypatch.setattr(world.assignments, verb, noting)

    noted("list")
    noted("owned_by")
    assert len(keeper.conversations().conversations) == 3 and {talk.name, recruit.name, subject.name} <= {*read}
    read.clear()
    assert keeper.conversation_counts().director == 0 and not {talk.name, recruit.name, subject.name} & {*read}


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
