"""`Sessions.find` says what `states` says of a session's last word: whom it heard last, what it said (one line, 200 characters at
most) and when it was archived, so that a brick above reads one definition of « whose turn » from any read of sessions (card 205, T1)."""

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.session import Start, Tell


def make(world, name: str, owner: str = "ticket:1"):
    told = world.sessions.tell(Tell(name=name, text="x", owner=owner, role="lead", start=Start(cwd="/w")), DIRECTOR)
    return told


def found(world, owner: str = "ticket:1"):
    return world.sessions.find(owner=owner, role="lead", archived=None)[0]


def test_a_session_hears_the_director_then_the_session_that_wrote_to_it(world):
    told = make(world, "s")
    assert found(world).heard == "director"
    world.agent.finish(told.run, result="Voilà.")
    world.sessions.sweep()
    other = Caller("session", make(world, "other", "ticket:2").session)
    world.sessions.tell(Tell(name="s", text="et moi"), other)
    world.sessions.sweep()
    assert found(world).heard == other.ref


def test_a_session_says_its_last_sentence_on_one_line_cut_at_200_characters(world):
    told = make(world, "s")
    world.agent.finish(told.run, result="Première ligne.\n" + "mot " * 100)
    world.sessions.sweep()
    said = found(world).said
    assert "\n" not in said and 0 < len(said) <= 200 and said.startswith("Première ligne.")


def test_a_run_that_said_nothing_leaves_it_empty(world):
    told = make(world, "s")
    assert found(world).said == ""
    world.agent.finish(told.run)
    world.sessions.sweep()
    assert found(world).said == ""


def test_archiving_sets_archived_at(world):
    told = make(world, "s")
    assert found(world).archived_at is None
    world.agent.finish(told.run)
    world.sessions.sweep()
    at = world.sessions.archive("s").archived_at
    assert found(world).archived_at == at
