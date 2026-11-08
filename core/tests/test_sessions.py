import pytest

from debussy.domain.session import Caller
from debussy.service.session_ops import Start, Tell
from debussy.service.sessions import SessionError

START = Start(cwd="/w", model="sonnet")


def tell(w, name, text, start=None, caller=Caller(), **kw):
    return w.sessions.tell(Tell(name=name, text=text, start=start, **kw), caller)


def test_tell_starts_a_new_session(world):
    t = tell(world, "alpha", "bonjour", START)
    assert (t.outcome, t.n, t.name) == ("started", 1, "alpha")
    launch, resumes = world.agent.launches[0]
    assert resumes is None and launch.prompt == "bonjour" and launch.cwd == "/w"
    d = world.sessions.get("alpha")
    assert d.session.status == "starting" and d.messages[0].state == "delivered" and d.messages[0].sender == "director"


def test_a_typo_never_starts_a_session(world):
    with pytest.raises(SessionError) as e:
        tell(world, "alpah", "x")
    assert e.value.exit == 1 and not world.agent.launches


def test_start_options_for_an_existing_session_are_exit_2(world):
    tell(world, "alpha", "a", START)
    with pytest.raises(SessionError) as e:
        tell(world, "alpha", "b", START)
    assert e.value.exit == 2


def test_invalid_name(world):
    with pytest.raises(SessionError) as e:
        tell(world, "Not Valid", "x", START)
    assert e.value.exit == 2


def test_message_during_a_run_is_queued_then_read_by_the_next_run(world):
    t = tell(world, "alpha", "un", START)
    q1 = tell(world, "alpha", "deux")
    q2 = tell(world, "alpha", "trois")
    assert q1.outcome == q2.outcome == "queued" and len(world.agent.launches) == 1
    world.agent.finish(t.run, result="ok", cost=0.5)
    swept = world.sessions.sweep()   # settles run 1, then wakes the session for the queue
    assert (swept.settled, swept.delivered) == (1, 1)
    assert world.sessions.get("alpha").runs[0].status == "done"
    launch, resumes = world.agent.launches[1]
    assert resumes == t.session and launch.prompt == "deux\n\n---\n\ntrois"   # one batch, in order


def test_tell_after_a_run_resumes(world):
    t = tell(world, "alpha", "un", START)
    world.agent.finish(t.run, result="ok", cost=0.25)
    world.sessions.sweep()
    r = tell(world, "alpha", "suite")
    assert (r.outcome, r.n) == ("resumed", 2)
    assert world.sessions.get("alpha").session.cost_usd == 0.25


def test_sweep_settles_failed_and_lost(world):
    a, b = tell(world, "a", "x", START), tell(world, "b", "x", START)
    world.agent.finish(a.run, rc=1, error=True, result="boom")
    world.agent.vanish(b.run)
    assert world.sessions.sweep().settled == 2
    assert world.sessions.get("a").session.status == "failed"
    assert world.sessions.get("b").session.status == "lost"


def test_capacity_holds_then_the_pass_delivers(world):
    small = type(world)(cap=1)
    a = tell(small, "a", "x", START)
    b = tell(small, "b", "y", START)
    assert b.outcome == "held" and small.sessions.get("b").session.status == "held"
    assert small.sessions.list().capacity.waiting == 1
    small.agent.finish(a.run)
    small.sessions.sweep()   # settles a, and wakes b in the same pass
    assert len(small.agent.launches) == 2 and small.sessions.get("b").session.status == "starting"


def test_pause_refuses_with_exit_3(world):
    world.paused = True
    with pytest.raises(SessionError) as e:
        tell(world, "alpha", "x", START)
    assert e.value.exit == 3 and e.value.code == "PAUSE" and not world.agent.launches


def test_failed_launch_keeps_the_message_for_the_pass(world):
    world.agent.refuse = "no claude"
    t = tell(world, "alpha", "x", START)
    assert t.outcome == "held"
    assert world.sessions.get("alpha").session.pending == 1
    world.agent.refuse = ""
    assert world.sessions.sweep().delivered == 1


def test_stop_kills_closes_and_frees_the_name(world):
    t = tell(world, "alpha", "x", START)
    s = world.sessions.stop("alpha", reason="enough")
    assert s.killed == t.run and world.agent.stopped
    assert world.sessions.get(t.session).runs[0].status == "stopped"
    assert world.sessions.list().sessions == []
    assert [x.name for x in world.sessions.list(closed=None).sessions] == ["alpha"]
    with pytest.raises(SessionError) as e:
        tell(world, "alpha", "again")
    assert e.value.exit == 3   # closed
    assert tell(world, "alpha", "again", START, fresh=True).outcome == "started"


def test_addressing_by_uuid_prefix(world):
    t = tell(world, "alpha", "x", START)
    assert world.sessions.get(t.session[:4]).session.name == "alpha"
    with pytest.raises(SessionError):
        world.sessions.get("nope")


def test_sender_is_derived_from_the_caller(world):
    tell(world, "alpha", "x", START, caller=Caller("session", session="beta"))
    assert world.sessions.get("alpha").messages[0].sender == "beta"


def test_get_steps_come_from_the_last_run(world):
    t = tell(world, "alpha", "x", START)
    world.agent.say(t.run, "je regarde")
    assert [s.text for s in world.sessions.get("alpha", steps=5).steps] == ["je regarde"]
    assert world.sessions.get("alpha").steps == []
