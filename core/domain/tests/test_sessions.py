import pytest

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Start, Tell

START = Start(cwd="/w", model="sonnet")


def tell(w, name, text, start=None, caller=DIRECTOR, **kw):
    return w.sessions.tell(Tell(name=name, text=text, start=start, **kw), caller)


def test_tell_starts_a_new_session(world):
    t = tell(world, "alpha", "bonjour", START)
    assert (t.outcome, t.n, t.name) == ("started", 1, "alpha")
    launch, resumes = world.agent.launches[0]
    assert resumes is None and launch.prompt == "bonjour" and launch.cwd == "/w"
    d = world.sessions.get("alpha")
    assert d.session.status == "starting" and d.messages[0].state == "delivered" and d.messages[0].sender == "director"


def test_a_typo_never_starts_a_session(world):
    with pytest.raises(DomainError) as e:
        tell(world, "alpah", "x")
    assert e.value.kind == Kind.NOT_FOUND and not world.agent.launches


def test_start_options_for_an_existing_session_are_exit_2(world):
    tell(world, "alpha", "a", START)
    with pytest.raises(DomainError) as e:
        tell(world, "alpha", "b", START)
    assert e.value.kind == Kind.INVALID


def test_invalid_name(world):
    with pytest.raises(DomainError) as e:
        tell(world, "Not Valid", "x", START)
    assert e.value.kind == Kind.INVALID


def test_message_during_a_run_is_queued_then_read_by_the_next_run(world):
    t = tell(world, "alpha", "un", START)
    q1 = tell(world, "alpha", "deux")
    q2 = tell(world, "alpha", "trois")
    assert q1.outcome == q2.outcome == "queued" and len(world.agent.launches) == 1
    world.agent.finish(t.run, result="ok", cost=0.5)
    swept = world.sessions.sweep()  # settles run 1, then wakes the session for the queue
    assert (swept.settled, swept.delivered) == (1, 1)
    assert world.sessions.get("alpha").runs[0].status == "done"
    launch, resumes = world.agent.launches[1]
    assert resumes == t.session and launch.prompt == "deux\n\n---\n\ntrois"  # one batch, in order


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
    small.sessions.sweep()  # settles a, and wakes b in the same pass
    assert len(small.agent.launches) == 2 and small.sessions.get("b").session.status == "starting"


def test_pause_refuses_with_exit_3(world):
    world.paused = True
    with pytest.raises(DomainError) as e:
        tell(world, "alpha", "x", START)
    assert e.value.kind == Kind.REFUSED and e.value.code == "PAUSE" and not world.agent.launches


def test_failed_launch_keeps_the_message_for_the_pass(world):
    world.agent.refuse = "no claude"
    t = tell(world, "alpha", "x", START)
    assert t.outcome == "held"
    assert world.sessions.get("alpha").session.pending == 1
    world.agent.refuse = ""
    assert world.sessions.sweep().delivered == 1


def test_stop_kills_the_run_and_the_session_stays_resumable(world):
    t = tell(world, "alpha", "x", START)
    s = world.sessions.stop("alpha")
    assert (s.killed, s.closed) == (t.run, False) and world.agent.stopped
    d = world.sessions.get("alpha")
    assert d.session.status == "stopped" and not d.session.closed and d.runs[0].status == "stopped"
    assert tell(world, "alpha", "reprends").outcome == "resumed"


def test_stop_with_a_reason_closes_and_frees_the_name(world):
    t = tell(world, "alpha", "x", START)
    s = world.sessions.stop("alpha", reason="enough")
    assert s.killed == t.run and s.closed and world.agent.stopped
    assert world.sessions.get(t.session).runs[0].status == "stopped"
    assert world.sessions.list().sessions == []
    assert [x.name for x in world.sessions.list(closed=None).sessions] == ["alpha"]
    with pytest.raises(DomainError) as e:
        tell(world, "alpha", "again")
    assert e.value.kind == Kind.REFUSED  # closed
    assert tell(world, "alpha", "again", START, fresh=True).outcome == "started"


def test_addressing_by_uuid_prefix(world):
    t = tell(world, "alpha", "x", START)
    assert world.sessions.get(t.session[:4]).session.name == "alpha"
    with pytest.raises(DomainError):
        world.sessions.get("nope")


def test_sender_is_derived_from_the_caller(world):
    beta = tell(world, "beta", "x", START)
    tell(world, "alpha", "x", START, caller=Caller("session", session=beta.session))
    assert world.sessions.get("alpha").messages[0].sender == "beta"  # shown by name
    assert world.store.messages.all(world.sessions.get("alpha").session.id)[0].sender == beta.session  # kept by id


def test_get_steps_come_from_the_last_run(world):
    t = tell(world, "alpha", "x", START)
    world.agent.say(t.run, "je regarde")
    assert [s.text for s in world.sessions.get("alpha", steps=5).steps] == ["je regarde"]
    assert world.sessions.get("alpha").steps == []


def test_owner_and_thread_are_recorded_at_creation(world):
    beta = tell(world, "beta", "x", START)
    tell(world, "alpha", "x", Start(cwd="/w", thread="fil-1"), caller=Caller("session", session=beta.session))
    v = world.sessions.get("alpha").session
    assert (v.owner, v.thread, v.model) == ("beta", "fil-1", "sonnet")
    assert tell(world, "gamma", "x", START).name == "gamma"
    assert world.sessions.get("gamma").session.owner == "director" and world.sessions.get("gamma").session.thread == ""


def test_list_filters_by_status_and_thread(world):
    a = tell(world, "a", "x", Start(thread="t1"))
    tell(world, "b", "x", Start(thread="t2"))
    world.agent.finish(a.run)
    world.sessions.sweep()
    assert {s.name for s in world.sessions.list().sessions} == {"a", "b"}
    assert [s.name for s in world.sessions.list(thread="t2").sessions] == ["b"]
    assert [s.name for s in world.sessions.list(status="done").sessions] == ["a"]
    with pytest.raises(DomainError) as e:
        world.sessions.list(status="sleeping")
    assert e.value.kind == Kind.INVALID


def test_list_counts_runs_pending_and_capacity(world):
    tell(world, "a", "x", START)
    tell(world, "a", "y")
    s = world.sessions.list().sessions[0]
    assert (s.runs, s.pending) == (1, 1)
    c = world.sessions.list().capacity
    assert (c.running, c.cap, c.waiting, c.paused) == (1, 4, 1, False)


def test_a_failed_message_is_reread_in_order_after_a_failed_launch(world):
    world.agent.refuse = "down"
    tell(world, "a", "un", START)
    tell(world, "a", "deux")  # no live run: tries to wake again, fails again, still pending
    world.agent.refuse = ""
    world.sessions.sweep()
    assert world.agent.launches[0][0].prompt == "un\n\n---\n\ndeux"


def test_the_trail_records_what_happened(world):
    t = tell(world, "a", "x", START)
    world.agent.finish(t.run)
    world.sessions.sweep()
    world.sessions.stop("a", reason="fin")
    verbs = [(e.verb, e.outcome) for e in world.store.events(t.session)]
    assert verbs == [("create", "ok"), ("tell", "ok"), ("settle", "done"), ("stop", "ok")]


def test_refusals_are_in_the_trail(world):
    world.paused = True
    s = None
    with pytest.raises(DomainError):
        tell(world, "a", "x", START)
    s = world.store.session("a")
    assert [(e.verb, e.outcome, e.detail) for e in world.store.events(s.id)][-1] == ("tell", "refused", "PAUSE")


def test_a_message_told_while_paused_to_an_existing_session_is_refused_not_kept(world):
    t = tell(world, "a", "x", START)
    world.agent.finish(t.run)
    world.sessions.sweep()
    world.paused = True
    with pytest.raises(DomainError):
        tell(world, "a", "y")
    assert world.sessions.get("a").session.pending == 0


def test_stopping_an_idle_session_kills_nothing_and_closes_only_with_a_reason(world):
    t = tell(world, "a", "x", START)
    world.agent.finish(t.run)
    world.sessions.sweep()
    s = world.sessions.stop("a")
    assert s.killed == "" and not world.agent.stopped and not world.sessions.get("a").session.closed
    world.sessions.stop("a", reason="fin")
    assert world.sessions.get("a").session.closed


def test_get_waits_for_the_live_run_to_end(world):
    t = tell(world, "a", "x", START)
    assert world.sessions.get("a", wait_s=0.15).session.status == "running"  # timed out, still going
    world.agent.finish(t.run, result="fini")
    d = world.sessions.get("a", wait_s=2)
    assert d.session.status == "done" and d.runs[0].result == "fini"


def test_get_wait_on_an_idle_session_returns_at_once(world):
    tell(world, "a", "x", START)
    world.sessions.stop("a")
    assert world.sessions.get("a", wait_s=5).session.status == "stopped"


def test_stopping_twice_keeps_the_first_closure(world):
    tell(world, "a", "x", START)
    world.sessions.stop("a", reason="premier")
    world.sessions.stop("a", reason="second")
    assert world.sessions.get("a").session.closed_reason == "premier"


def test_cost_so_far_is_shown_while_the_run_goes(world):
    t = tell(world, "a", "x", START)
    world.agent._runs[t.run]["summary"] = __import__("debussy.session.runner", fromlist=["x"]).Summary(cost=0.07)
    world.sessions.sweep()
    assert world.sessions.get("a").session.status == "running" and world.sessions.get("a").runs[0].cost_usd == 0.07


def test_sweep_is_idempotent(world):
    t = tell(world, "a", "x", START)
    world.agent.finish(t.run, cost=0.5)
    assert world.sessions.sweep().settled == 1
    again = world.sessions.sweep()
    assert (again.settled, again.delivered) == (0, 0) and world.sessions.get("a").session.cost_usd == 0.5


def test_a_session_may_be_told_by_uuid(world):
    t = tell(world, "a", "x", START)
    world.agent.finish(t.run)
    world.sessions.sweep()
    assert tell(world, t.session, "encore").outcome == "resumed"


def test_empty_text_is_a_validation_error(world):
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        Tell(name="a", text="")


# ---- a name is optional at creation, the effort is a closed choice


def test_a_session_started_without_a_name_gets_a_unique_one(world):
    a = tell(world, "", "un", START)
    b = tell(world, "", "deux", START)
    assert a.name.startswith("session-") and b.name.startswith("session-") and a.name != b.name
    assert world.sessions.get(a.name).session.id == a.session


def test_no_name_and_nothing_to_start_it_with_is_invalid(world):
    with pytest.raises(DomainError) as e:
        tell(world, "", "x")
    assert e.value.kind == Kind.INVALID and not world.agent.launches


def test_the_effort_is_kept_and_reaches_the_run(world):
    tell(world, "alpha", "x", Start(cwd="/w", model="opus", effort="high"))
    assert world.agent.launches[0][0].effort == "high"
    assert world.sessions.get("alpha").session.effort == "high"


def test_no_effort_is_the_claude_default(world):
    tell(world, "alpha", "x", START)
    assert world.agent.launches[0][0].effort == "" and world.sessions.get("alpha").session.effort == ""


def test_an_unknown_effort_is_invalid_and_starts_nothing(world):
    with pytest.raises(DomainError) as e:
        tell(world, "alpha", "x", Start(cwd="/w", effort="enormous"))
    assert e.value.kind == Kind.INVALID and not world.agent.launches
