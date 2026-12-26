"""The skills the runs of the sessions called, added up over a scope and kept once a run has ended: the stream of an
ended run is read once, a live one at each read. Through `Sessions`, on a FakeAgent and an in-memory ledger."""

import threading
from concurrent.futures import ThreadPoolExecutor

from debussy.session import Sessions, Start, Tell


def run_of(w, name, text="go", *, owner="ticket:1", role="lead"):
    return w.sessions.tell(Tell(name=name, text=text, owner=owner, role=role, start=Start(cwd="/w"))).run


def called(w, run, *skills):
    for s in skills:
        w.agent.call(run, "Skill", s, skill=s)


def end(w, run):
    w.agent.finish(run, result="ok")
    w.sessions.sweep()


def seen(w):
    """The runs whose stream the FakeAgent reads for their skills from now on, one entry per read."""
    asked = []
    skills = w.agent.skills

    def counting(ref):
        asked.append(ref.run)
        return skills(ref)

    w.agent.skills = counting
    return asked


def read(w, role=""):
    return {k.name: (k.calls, k.last) for k in w.sessions.skill_calls(role=role)}


def test_the_skills_called_add_up_over_every_session_archived_ones_too(world):
    one = run_of(world, "one")
    called(world, one, "debussy:tdd", "debussy:tdd", "verify")
    end(world, one)
    world.sessions.archive("one")
    two = run_of(world, "two", owner="ticket:2")
    called(world, two, "debussy:tdd")
    end(world, two)
    found = read(world)
    assert {n: c for n, (c, _) in found.items()} == {"debussy:tdd": 3, "verify": 1}  # the names as Claude Code writes them
    assert found["debussy:tdd"][1] == world.sessions.get("two").runs[0].started_at


def test_a_live_run_counts_at_each_read_and_is_kept_once_ended(world):
    one = run_of(world, "one")
    called(world, one, "tdd")
    asked = seen(world)
    assert read(world)["tdd"][0] == 1
    called(world, one, "tdd")
    assert read(world)["tdd"][0] == 2  # read again: a live run is never kept
    assert asked == [one, one]
    end(world, one)
    assert read(world)["tdd"][0] == 2
    asked.clear()
    assert read(world)["tdd"][0] == 2
    assert asked == []


def test_a_role_reads_and_counts_its_own_runs_alone(world):
    mine = run_of(world, "mine", role="lead")
    theirs = run_of(world, "theirs", owner="ticket:2", role="review")
    called(world, mine, "tdd")
    called(world, theirs, "verify")
    end(world, mine)
    end(world, theirs)
    assert read(world, role="lead") == {"tdd": (1, world.sessions.get("mine").runs[0].started_at)}
    assert set(read(world)) == {"tdd", "verify"}


def test_a_run_that_ends_keeps_its_skills_unasked(world):
    one = run_of(world, "one")
    called(world, one, "tdd")
    end(world, one)
    asked = seen(world)
    assert read(world)["tdd"][0] == 1
    assert asked == []


def test_a_run_with_no_stream_is_kept_as_calling_nothing(world):
    one = run_of(world, "one")
    end(world, one)
    asked = seen(world)
    assert read(world) == {}
    assert asked == []


def stopped(w, n):
    """A run stopped is never settled: nothing keeps what it called."""
    run = run_of(w, f"s{n}", owner=f"ticket:{n}")
    called(w, run, "tdd")
    w.sessions.stop(f"s{n}")
    return run


def test_the_pass_catches_up_the_runs_never_read_five_at_a_time_latest_first_then_stops(world):
    runs = [stopped(world, n) for n in range(7)]
    world.at = "2026-11-08T23:00:00Z"
    asked = seen(world)
    world.sessions.sweep()
    assert asked == runs[:1:-1]  # the five latest
    asked.clear()
    world.sessions.sweep()
    assert asked == runs[1::-1]
    asked.clear()
    world.sessions.sweep()
    assert asked == [] and read(world)["tdd"][0] == 7


def test_a_run_just_stopped_is_left_a_while_before_it_is_read_and_kept_for_good(world):
    run = stopped(world, 1)
    asked = seen(world)
    world.sessions.sweep()
    assert asked == []  # its process may still be writing
    world.at = "2026-11-08T23:00:00Z"
    world.sessions.sweep()
    assert asked == [run]


def test_a_stopped_run_s_servers_are_caught_up_with_its_skills(world):
    run = run_of(world, "one")
    world.agent.call(run, "mcp__github__search", "q")
    world.sessions.stop("one")
    started = world.sessions.get("one").runs[0].started_at
    world.at = "2026-11-08T23:00:00Z"
    world.sessions.sweep()
    assert [c.servers for c in world.sessions.calls(started[:10])] == [{"github": 1}]


def test_once_caught_up_a_run_stopped_by_another_process_is_still_read(world, tmp_path):
    run = run_of(world, "one")
    called(world, run, "tdd")
    world.at = "2026-11-08T12:00:00Z"
    world.sessions.sweep()  # nothing left to catch up, the run seen live
    elsewhere = Sessions(world.ledger, world.agent, media=tmp_path, runners=world.runners)
    elsewhere.stop("one")
    asked = seen(world)
    world.sessions.sweep()
    world.at = "2999-01-01T00:00:00Z"
    world.sessions.sweep()
    assert asked == [run]


def test_the_calls_of_a_day_are_the_skills_and_the_servers_really_called_read_from_the_ledger_alone(world):
    one = run_of(world, "one")
    called(world, one, "tdd", "tdd")
    world.agent.init(one, servers=(("github", "connected"), ("idle", "connected")))
    world.agent.call(one, "mcp__github__search", "q")
    end(world, one)
    end(world, run_of(world, "quiet", owner="ticket:2"))  # it called nothing: not there
    started = world.sessions.get("one").runs[0].started_at
    asked = seen(world)
    [got] = world.sessions.calls(started[:10])
    assert (got.session, got.at, got.skills, got.servers) == (world.sessions.get("one").session.id, started, {"tdd": 2}, {"github": 1})
    assert world.sessions.calls("1999-01-01") == [] and asked == []


class Queued:
    """A lock that says when it is waited for."""

    def __init__(self):
        self._lock, self.awaited = threading.Lock(), threading.Event()

    def __enter__(self):
        if not self._lock.acquire(blocking=False):
            self.awaited.set()
            self._lock.acquire()

    def __exit__(self, *_):
        self._lock.release()


def test_who_asks_while_the_history_is_read_waits_for_it_and_reads_none_of_it_again(world):
    one = run_of(world, "one")
    called(world, one, "tdd")
    world.sessions.stop("one")  # ended, and nothing kept its skills
    asked, reading, history = seen(world), threading.Event(), Queued()
    world.sessions._history = history
    counting = world.agent.skills

    def held(ref):
        reading.set()
        assert history.awaited.wait(5)  # until the other asks
        return counting(ref)

    world.agent.skills = held
    with ThreadPoolExecutor(1) as other:
        first = other.submit(read, world)
        assert reading.wait(5)
        assert read(world) == first.result(5)
    assert asked == [one]


def test_an_agent_s_own_are_read_beside_the_whole_history_and_wait_for_none_of_it(world):
    mine, other = run_of(world, "one", role="writer"), run_of(world, "two")
    for name, run in (("one", mine), ("two", other)):
        called(world, run, "tdd")
        world.sessions.stop(name)
    counting, reading, answered = world.agent.skills, threading.Event(), threading.Event()

    def held(ref):
        if ref.run == other:  # the history's alone, held back until the agent's own have answered
            reading.set()
            assert answered.wait(5)
        return counting(ref)

    world.agent.skills = held
    with ThreadPoolExecutor(1) as whole:
        history = whole.submit(read, world)
        assert reading.wait(5)
        assert [calls for calls, _ in read(world, role="writer").values()] == [1]
        answered.set()
        assert [calls for calls, _ in history.result(5).values()] == [2]
    assert read(world)["tdd"][0] == 2, "a run two asks read is kept once"


def test_a_stopped_run_whose_skills_were_read_first_still_gets_its_servers(world):
    run = run_of(world, "one")
    world.agent.call(run, "mcp__github__search", "q")
    world.sessions.stop("one")
    read(world)  # before the pass: its skills are kept, its servers are not yet
    started = world.sessions.get("one").runs[0].started_at
    world.at = "2026-11-08T23:00:00Z"
    asked = seen(world)
    world.sessions.sweep()
    assert [c.servers for c in world.sessions.calls(started[:10])] == [{"github": 1}]
    assert asked == [run]
    asked.clear()
    world.sessions.sweep()
    assert asked == []  # its servers are kept: not read again
