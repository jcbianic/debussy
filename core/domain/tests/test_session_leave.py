"""A session that leaves (`leave`, ADR 0042 D5 ter): its last run reads the request alone, everything else waits for its relief
(`hand_over`). Through `Sessions`, on a FakeAgent and an in-memory ledger."""

import pytest

from debussy.kernel.errors import DomainError
from debussy.session import Attachment, LaunchTerms, Sessions, Start, Tell

ASK = "Écris ta passation."
START = Start(cwd="/w", model="opus")


def tell(w, text, name="lead", **kw):
    return w.sessions.tell(Tell(name=name, text=text, start=START, **kw))


def again(w, text, files=()):
    return w.sessions.tell(Tell(name="lead", text=text, files=list(files)))


def rest(w, said="Fait."):
    """A session at rest after its first run, its id."""
    t = tell(w, "un")
    w.agent.finish(t.run, result=said)
    w.sessions.sweep()
    return t.session


def leaving(w, key):
    return w.sessions.get(key).session.leaving


def last_run(w, key):
    return w.sessions.get(key).runs[-1]


@pytest.mark.proves("661:C2")
def test_the_last_run_reads_the_request_alone_and_what_is_told_goes_to_the_relief(world):
    key = rest(world)
    assert leaving(world, key) == ""
    world.sessions.leave(key, ASK)
    assert leaving(world, key) == "asked" and len(world.agent.launches) == 1
    before = again(world, "avant", [Attachment(name="a.txt", data=b"a")])
    assert before.outcome == "held"
    world.sessions.sweep()
    assert world.agent.launches[-1][0].prompt == ASK
    during = again(world, "pendant")
    assert during.outcome == "held"
    world.agent.finish(last_run(world, key).id, result="Ma passation.")
    world.sessions.sweep()
    world.sessions.sweep()
    assert leaving(world, key) == "wrote" and len(world.sessions.get(key).runs) == 2

    relief = world.sessions.hand_over(key, Tell(name="lead", text="Tu prends la relève.", start=START), "relevée")
    prompt = world.agent.launches[-1][0].prompt
    assert relief.session != key and ASK not in prompt
    assert prompt.index("Tu prends la relève.") < prompt.index("avant") < prompt.index("pendant")
    assert "a.txt" in prompt


@pytest.mark.proves("661:C3")
def test_asking_again_after_a_restart_gives_one_last_run(world):
    key = rest(world)
    world.sessions.leave(key, ASK)
    other = Sessions(world.ledger, world.agent, media=world.folder.parent / "media")
    other.leave(key, ASK)
    other.sweep()
    other.leave(key, ASK)
    other.sweep()
    assert len(other.get(key).runs) == 2 and [m.body for m in other.get(key).messages].count(ASK) == 1


@pytest.mark.proves("661:C8")
def test_a_session_whose_run_goes_on_is_not_asked_to_leave(world):
    t = tell(world, "un")
    with pytest.raises(DomainError) as e:
        world.sessions.leave(t.session, ASK)
    assert e.value.code == "WORKING"
    assert leaving(world, t.session) == "" and [m.body for m in world.sessions.get(t.session).messages] == ["un"]


def test_the_pause_refuses_to_ask(world):
    key = rest(world)
    world.paused = True
    with pytest.raises(DomainError) as e:
        world.sessions.leave(key, ASK)
    assert e.value.code == "PAUSE" and leaving(world, key) == ""


@pytest.mark.proves("661:C4")
@pytest.mark.parametrize("end", [{"result": "", "rc": 0}, {"result": "boum", "rc": 1}])
def test_a_last_run_that_says_nothing_or_fails_is_silent(world, end):
    key = rest(world)
    world.sessions.leave(key, ASK)
    world.sessions.sweep()
    world.agent.finish(last_run(world, key).id, **end)
    world.sessions.sweep()
    world.sessions.sweep()
    assert leaving(world, key) == "silent" and len(world.sessions.get(key).runs) == 2


@pytest.mark.proves("661:C4")
def test_a_last_run_that_could_not_be_launched_is_silent_and_not_asked_again(world):
    key = rest(world)
    world.sessions.leave(key, ASK)
    world.agent.refuse = "non"
    world.sessions.sweep()
    world.sessions.sweep()
    assert leaving(world, key) == "silent" and len(world.sessions.get(key).runs) == 2


@pytest.mark.proves("661:C4")
def test_a_last_run_still_going_after_ten_minutes_is_stopped(world):
    key = rest(world)
    world.sessions.leave(key, ASK)
    world.at = "2026-11-09T10:00:00Z"
    world.sessions.sweep()
    world.at = "2026-11-09T10:10:00Z"
    world.sessions.sweep()
    assert last_run(world, key).status in ("starting", "running")
    world.at = "2026-11-09T10:10:01Z"
    world.sessions.sweep()
    assert last_run(world, key).status == "stopped" and leaving(world, key) == "silent"


@pytest.mark.proves("661:C4")
def test_a_last_run_that_ended_while_the_engine_was_off_keeps_what_it_wrote(world):
    key = rest(world)
    world.sessions.leave(key, ASK)
    world.at = "2026-11-09T10:00:00Z"
    world.sessions.sweep()
    world.agent.finish(last_run(world, key).id, result="Ma passation.")
    world.at = "2026-11-09T12:00:00Z"
    world.sessions.sweep()
    assert leaving(world, key) == "wrote"


def test_a_session_that_leaves_neither_gives_way_nor_is_resumed_past_its_threshold(world):
    t = tell(world, "un")
    world.agent.usage(t.run, used=190_000, window=200_000)
    world.agent.finish(t.run)
    world.sessions.sweep()
    key = t.session
    world.sessions.leave(key, ASK)
    world.terms_of = lambda owner, role: LaunchTerms(at=0.7, hold=True)
    world.sessions.sweep()
    assert world.agent.launches[-1][0].prompt == ASK


def test_a_session_relieved_then_woken_answers(world):
    key = rest(world)
    world.sessions.leave(key, ASK)
    world.sessions.sweep()
    world.agent.finish(last_run(world, key).id, result="Ma passation.")
    world.sessions.sweep()
    world.sessions.hand_over(key, Tell(name="lead", text="relève", start=START), "relevée")
    woken = world.sessions.tell(Tell(name=key, text="où en étais-tu ?"))
    assert woken.outcome == "resumed" and world.agent.launches[-1][0].prompt == "où en étais-tu ?"


def test_an_archived_session_drops_the_request_it_had_not_read(world):
    key = rest(world)
    world.sessions.leave(key, ASK)
    world.sessions.archive(key)
    world.sessions.sweep()
    assert len(world.agent.launches) == 1


@pytest.mark.proves("661:C4")
def test_a_last_run_the_owner_refuses_to_launch_is_silent(world):
    key = rest(world)
    world.sessions.leave(key, ASK)
    world.terms_of = lambda owner, role: LaunchTerms(at=0.7, hold=True, refused="hook absent")
    world.sessions.sweep()
    world.sessions.sweep()
    assert leaving(world, key) == "silent" and len(world.sessions.get(key).runs) == 1
    assert [x.detail for x in world.sessions.trail(key) if x.verb == "leave" and x.outcome == "refused"] == ["REFUSED"]


@pytest.mark.proves("661:C4")
@pytest.mark.parametrize("barrier", ["paused", "held"])
def test_a_refused_last_run_still_waits_under_the_pause_and_a_closed_quota(world, barrier):
    key = rest(world)
    world.sessions.leave(key, ASK)
    world.terms_of = lambda owner, role: LaunchTerms(at=0.7, refused="hook absent")
    setattr(world, barrier, True if barrier == "paused" else "quota atteint")
    for _ in range(3):
        world.sessions.sweep()
    assert leaving(world, key) == "asked"
