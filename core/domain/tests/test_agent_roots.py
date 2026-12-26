"""`Chains.roots`: whom each session works for in the end, climbing through its owners (the session above a sub-session, the
assignment that plays a session, the assignment that delegated to it), in a number of reads that does not grow with the sessions asked.
The owners are made up (`ticket:7`)."""

from debussy.agent import AssignmentTell, Birth
from debussy.kernel.caller import DIRECTOR
from debussy.session import Start, Tell


def born(world, name, owner, **birth):
    return world.assignments.tell(AssignmentTell(name=name, text="x", birth=Birth(role="lead", owner=owner, **birth)), DIRECTOR)


def key(world, name) -> str:
    key: str = world.assignments.get(name).assignment.key
    return key


def sid(world, name) -> str:
    id: str = world.sessions.get(name).session.id
    return id


def below(world, name, above):
    """A sub-session of the session `above`."""
    world.sessions.tell(Tell(name=name, text="x", start=Start(owner=f"session:{above}", cwd="/w")), DIRECTOR)
    return sid(world, name)


def test_a_session_is_climbed_to_the_owner_of_the_agents_above_it(world):
    born(world, "handler", "ticket:7")
    born(world, "review", key(world, "handler"))
    helper = below(world, "helper", "review")
    deeper = below(world, "deeper", "helper")
    world.sessions.tell(Tell(name="by-hand", text="x", owner="ticket:8", role="lead", start=Start(cwd="/w")), DIRECTOR)
    world.sessions.tell(Tell(name="mine", text="x", start=Start(cwd="/w")), DIRECTOR)
    asked = [sid(world, n) for n in ("handler", "review", "by-hand", "mine")] + [helper, deeper]
    assert world.assignments.chains.roots(asked) == {
        sid(world, "handler"): ("ticket:7", False, ""),
        sid(world, "review"): ("ticket:7", False, ""),
        helper: ("ticket:7", False, ""),
        deeper: ("ticket:7", False, ""),
        sid(world, "by-hand"): ("ticket:8", False, ""),
        sid(world, "mine"): ("director", False, ""),
    }


def test_a_climb_through_a_read_only_assignment_says_so(world):
    born(world, "talk", "ticket:7", read_only=True)
    born(world, "aside", "ticket:7")
    helper = below(world, "helper", "talk")
    assert world.assignments.chains.roots([helper, sid(world, "aside")]) == {
        helper: ("ticket:7", True, ""),
        sid(world, "aside"): ("ticket:7", False, ""),
    }


def test_a_session_the_ledger_does_not_know_is_left_out_and_nothing_asks_nothing(world):
    born(world, "handler", "ticket:7")
    assert world.assignments.chains.roots(["id-0099", sid(world, "handler")]) == {sid(world, "handler"): ("ticket:7", False, "")}
    with world.ledger.metered() as took:
        assert world.assignments.chains.roots([]) == {}
    assert took.statements == 0


def test_the_climb_of_ten_sessions_reads_no_more_than_the_climb_of_one(world):
    born(world, "handler", "ticket:7")
    helpers = []
    for n in range(10):
        born(world, f"review-{n}", key(world, "handler"))
        helpers.append(below(world, f"helper-{n}", f"review-{n}"))
    with world.ledger.metered() as one:
        world.assignments.chains.roots(helpers[:1])
    with world.ledger.metered() as ten:
        got = world.assignments.chains.roots(helpers)
    assert set(got.values()) == {("ticket:7", False, "")} and len(got) == 10
    assert ten.statements == one.statements


def test_a_climb_says_the_thread_of_the_last_assignment_on_the_way(world):
    born(world, "talk", "ticket:7", thread="held:1.9.0")
    born(world, "aside", "ticket:7")
    helper = below(world, "helper", "talk")
    got = world.assignments.chains.roots([helper, sid(world, "aside")])
    assert (got[helper][2], got[sid(world, "aside")][2]) == ("held:1.9.0", "")
