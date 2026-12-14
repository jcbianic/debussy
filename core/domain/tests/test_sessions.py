"""`Sessions` through its interface, on a FakeAgent and an in-memory ledger: its verbs and the pass."""

from dataclasses import replace

import pytest
from pydantic import ValidationError

from debussy.kernel.caller import DIRECTOR, Caller, engine
from debussy.kernel.errors import DomainError, Kind
from debussy.schema import open_ledger
from debussy.session import FakeAgent, Sessions, Start, Tell
from debussy.session.model import LAUNCH_S

START = Start(cwd="/w", model="sonnet")


def tell(w, name, text, start=None, caller=DIRECTOR):
    return w.sessions.tell(Tell(name=name, text=text, start=start), caller)


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def settle(w, told, **kw):
    w.agent.finish(told.run, **kw)
    w.sessions.sweep()


# ---- tell: start, queue, resume, hold, refuse


def test_tell_starts_a_new_session(world):
    t = tell(world, "alpha", "bonjour", START)
    assert (t.outcome, t.n, t.name) == ("started", 1, "alpha")
    launch, resumes = world.agent.launches[0]
    assert resumes is None and launch.prompt == "bonjour" and launch.cwd == "local:w"
    d = world.sessions.get("alpha")
    assert d.session.status == "starting" and d.messages[0].state == "delivered" and d.messages[0].sender == "director"


def test_a_session_started_in_the_runtime_is_launched_with_a_key_and_shown_at_its_path(world):
    runtime = world.folder.parent / "runtime"
    tell(world, "alpha", "x", Start(cwd=str(runtime / "work/224"), model="sonnet"))
    assert world.agent.launches[-1][0].cwd == "runtime:work/224"
    assert world.sessions.get("alpha").session.cwd == str(runtime / "work/224")


def test_a_folder_under_no_root_is_launched_as_a_local_key(world):
    tell(world, "alpha", "x", Start(cwd="/srv/clone", model="sonnet"))
    assert world.agent.launches[-1][0].cwd == "local:srv/clone"
    assert world.sessions.get("alpha").session.cwd == "/srv/clone"


def test_the_longest_root_wins(tmp_path):
    agent = FakeAgent()
    sessions = Sessions(open_ledger(":memory:"), agent, media=tmp_path, roots={"instance": tmp_path, "runtime": tmp_path / "runtime"})
    sessions.tell(Tell(name="a", text="x", start=Start(cwd=str(tmp_path / "runtime/work"))), DIRECTOR)
    sessions.tell(Tell(name="b", text="x", start=Start(cwd=str(tmp_path / "docs"))), DIRECTOR)
    assert [x[0].cwd for x in agent.launches] == ["runtime:work", "instance:docs"]


def test_a_session_kept_with_an_absolute_cwd_is_keyed_at_its_next_launch(world):
    first = tell(world, "alpha", "x", START)
    world.store.save_session(replace(world.store.session(first.session), cwd="/w"))
    settle(world, first)
    tell(world, "alpha", "y")
    assert world.agent.launches[-1][0].cwd == "local:w"


def test_a_session_kept_with_an_absolute_cwd_gets_its_key_in_the_ledger_at_its_next_launch(world):
    first = tell(world, "alpha", "x", START)
    world.store.save_session(replace(world.store.session(first.session), cwd="/w"))
    settle(world, first)
    assert world.store.session(first.session).cwd == "/w"
    tell(world, "alpha", "y")
    assert world.store.session(first.session).cwd == "local:w"
    assert world.sessions.get("alpha").session.cwd == "/w"  # the views still show the path


def test_a_view_shows_the_key_of_a_root_this_process_has_not_instead_of_failing(world):
    first = tell(world, "alpha", "x", START)
    tell(world, "beta", "x", START)
    world.store.save_session(replace(world.store.session(first.session), cwd="elsewhere:srv/x"))
    page = world.sessions.list()
    assert sorted(s.cwd for s in page.sessions) == ["/w", "elsewhere:srv/x"]
    assert world.sessions.get("alpha").session.cwd == "elsewhere:srv/x"


def test_a_relative_cwd_with_a_colon_is_a_path_when_it_says_so_and_a_key_of_an_unknown_root_is_refused_at_the_tell(world):
    assert kind_of(lambda: tell(world, "alpha", "x", Start(cwd="a:b", model="sonnet"))) == (Kind.INVALID, "PLACE")
    assert not world.agent.launches
    tell(world, "beta", "x", Start(cwd="./a:b", model="sonnet"))
    assert world.agent.launches[-1][0].cwd.startswith("local:") and world.agent.launches[-1][0].cwd.endswith("/a:b")


def test_a_key_that_climbs_out_of_its_root_is_refused(world):
    assert kind_of(lambda: tell(world, "alpha", "x", Start(cwd="runtime:../etc", model="sonnet"))) == (Kind.INVALID, "PLACE")
    assert not world.agent.launches


def test_a_typo_never_starts_a_session(world):
    assert kind_of(lambda: tell(world, "alpah", "x")) == (Kind.NOT_FOUND, "UNKNOWN") and not world.agent.launches


def test_start_options_for_an_existing_session_are_refused(world):
    tell(world, "alpha", "a", START)
    assert kind_of(lambda: tell(world, "alpha", "b", START)) == (Kind.REFUSED, "EXISTS")


def test_invalid_name(world):
    assert kind_of(lambda: tell(world, "Not Valid", "x", START)) == (Kind.INVALID, "NAME")


def test_a_title_at_creation_is_one_line_trimmed_or_refused_and_nothing_is_written(world):
    t = tell(world, "alpha", "x", Start(cwd="/w", title="  Le but  "))
    assert world.sessions.get(t.session).session.title == "Le but"
    for bad in ("deux\nlignes", "x" * 121):
        assert kind_of(lambda bad=bad: tell(world, "beta", "y", Start(cwd="/w", title=bad))) == (Kind.INVALID, "TITLE")
    assert [s.name for s in world.sessions.list(archived=None).sessions] == ["alpha"] and len(world.agent.launches) == 1
    assert (
        world.store.events("") == []
    )  # no line of the trail either: an invalid request is not an act (a session that is not there has no trail to read)


def test_message_during_a_run_is_queued_then_read_by_the_next_run(world):
    t = tell(world, "alpha", "un", START)
    q1, q2 = tell(world, "alpha", "deux"), tell(world, "alpha", "trois")
    assert q1.outcome == q2.outcome == "queued" and (q1.run, q1.n) == (t.run, 1) and len(world.agent.launches) == 1
    world.agent.finish(t.run, result="ok", cost=0.5)
    swept = world.sessions.sweep()  # settles run 1, then wakes the session for the queue
    assert (swept.settled, swept.delivered) == (1, 1)
    assert world.sessions.get("alpha").runs[0].status == "done"
    launch, resumes = world.agent.launches[1]
    assert resumes == t.session and launch.prompt == "deux\n\n---\n\ntrois"  # one batch, in order


def test_tell_after_a_run_resumes(world):
    t = tell(world, "alpha", "un", START)
    settle(world, t, result="ok", cost=0.25)
    r = tell(world, "alpha", "suite")
    assert (r.outcome, r.n) == ("resumed", 2) and world.sessions.get("alpha").session.cost_usd == 0.25


def test_capacity_holds_then_the_pass_delivers(world):
    small = type(world)(cap=1)
    a = tell(small, "a", "x", START)
    b = tell(small, "b", "y", START)
    assert b.outcome == "held" and "en attente d'une place" in b.why and small.sessions.get("b").session.status == "held"
    assert small.sessions.list().capacity.waiting == 1
    assert small.sessions.sweep().delivered == 0  # a still runs: the barrier still holds b
    small.agent.finish(a.run)
    small.sessions.sweep()  # settles a, and wakes b in the same pass
    assert len(small.agent.launches) == 2 and small.sessions.get("b").session.status == "starting"


def test_pause_refuses_and_writes_nothing_but_the_trail(world):
    world.paused = True
    assert kind_of(lambda: tell(world, "alpha", "x", START)) == (Kind.REFUSED, "PAUSE")
    assert not world.agent.launches and world.sessions.list(archived=None).sessions == []
    assert [(e.verb, e.outcome, e.detail) for e in world.store.events("")] == [("tell", "refused", "PAUSE alpha")]


def test_a_message_told_while_paused_to_an_existing_session_is_refused_not_kept(world):
    settle(world, tell(world, "a", "x", START))
    world.paused = True
    assert kind_of(lambda: tell(world, "a", "y"))[0] == Kind.REFUSED
    assert world.sessions.get("a").session.pending == 0
    assert next((e.verb, e.outcome) for e in world.sessions.trail("a")) == ("tell", "refused")


def test_failed_launch_keeps_the_message_for_the_pass(world):
    world.agent.refuse = "no claude"
    t = tell(world, "alpha", "x", START)
    assert t.outcome == "held" and "lancement" in t.why
    d = world.sessions.get("alpha")
    assert d.session.pending == 1 and d.runs[0].status == "failed" and d.runs[0].result == "no claude"
    world.agent.refuse = ""
    assert world.sessions.sweep().delivered == 1


def test_a_failed_message_is_reread_in_order_after_a_failed_launch(world):
    world.agent.refuse = "down"
    tell(world, "a", "un", START)
    tell(world, "a", "deux")  # no live run: tries to wake again, fails again, still pending
    world.agent.refuse = ""
    world.sessions.sweep()
    assert world.agent.launches[0][0].prompt == "un\n\n---\n\ndeux"


def test_a_run_stopped_between_its_commit_and_its_launch_is_killed(world):
    launch = world.agent.launch

    def stop_first(launched):
        world.sessions.stop(launched.session, reason="trop tard")  # another caller, between the commit and the launch
        return launch(launched)

    world.agent.launch = stop_first
    t = tell(world, "alpha", "x", START)
    killed = world.agent.stopped[-1]  # `stop` found no process yet; the launch kills the one it just started
    assert (killed.run, killed.pid is not None) == (t.run, True) and world.sessions.get("alpha").runs[0].status == "stopped"


def test_a_run_the_pass_finds_before_its_process_is_left_to_its_launch(world):
    t = tell(world, "alpha", "un", START)
    settle(world, t, result="ok")
    send, swept = world.agent.send, []

    def pass_first(session, launched):
        swept.append(world.sessions.sweep())  # the pass, in another thread or process, between the commit and the process
        return send(session, launched)

    world.agent.send = pass_first
    r = tell(world, "alpha", "deux")
    assert swept[0].settled == 0 and not world.agent.stopped  # not lost: its launch is under way, and its process is not killed
    world.agent.finish(r.run, result="Réponse à : deux")
    world.sessions.sweep()
    assert [x.status for x in world.sessions.get("alpha").runs] == ["done", "done"]


def test_a_run_whose_launch_never_ended_is_lost_once_its_launch_is_overdue(world):
    def crash(launched):
        raise RuntimeError("the launcher died")  # its process neither started nor failed: no pid is ever written

    world.agent.launch = crash
    world.at = "2026-11-08T10:00:00Z"
    with pytest.raises(RuntimeError):
        tell(world, "alpha", "x", START)
    world.at = f"2026-11-08T10:00:{LAUNCH_S:02d}Z"
    assert world.sessions.sweep().settled == 0 and world.sessions.get("alpha").runs[0].status == "starting"
    world.at = f"2026-11-08T10:00:{LAUNCH_S + 1:02d}Z"
    assert world.sessions.sweep().settled == 1 and world.sessions.get("alpha").runs[0].status == "lost"


def test_the_pass_leaves_alone_a_run_stopped_while_it_looked(world):
    t = tell(world, "alpha", "x", START)
    observe = world.agent.observe

    def stop_meanwhile(ref, steps=0):
        ev = observe(ref, steps)
        world.agent.finish(t.run)  # the process ended…
        world.sessions.stop("alpha", reason="assez")  # …and someone stopped the run before the pass wrote it
        return ev

    world.agent.observe = stop_meanwhile
    assert world.sessions.sweep().settled == 0
    world.agent.observe = observe
    assert world.sessions.get("alpha").runs[0].status == "stopped"


# ---- the pass


def test_sweep_settles_failed_and_lost(world):
    a, b = tell(world, "a", "x", START), tell(world, "b", "x", START)
    world.agent.finish(a.run, rc=1, error=True, result="boom")
    world.agent.vanish(b.run)
    assert world.sessions.sweep().settled == 2
    assert world.sessions.get("a").session.status == "failed" and world.sessions.get("b").session.status == "lost"


def test_cost_so_far_is_shown_while_the_run_goes(world):
    t = tell(world, "a", "x", START)
    world.agent.spend(t.run, 0.07)
    world.sessions.sweep()
    d = world.sessions.get("a")
    assert d.session.status == "running" and d.runs[0].cost_usd == 0.07 and d.session.cost_usd == 0.07


def test_sweep_is_idempotent(world):
    t = tell(world, "a", "x", START)
    world.agent.finish(t.run, cost=0.5)
    assert world.sessions.sweep().settled == 1
    again = world.sessions.sweep()
    assert (again.settled, again.delivered) == (0, 0) and world.sessions.get("a").session.cost_usd == 0.5


def test_the_end_of_a_sub_sessions_run_wakes_its_owner(world):
    mother = tell(world, "mere", "délègue", START)
    settle(world, mother)
    child = tell(world, "fille", "fais-le", Start(owner="session:mere", cwd="/w"), caller=Caller("session", mother.session))
    world.agent.finish(child.run, result="C'est fait : 3 fichiers.", rc=0)
    swept = world.sessions.sweep()
    assert (swept.settled, swept.delivered) == (1, 1)  # the child's end, then the owner woken in the same pass
    told = world.sessions.get("mere").messages[-1]
    assert told.sender == child.session and told.state == "delivered"  # the sub-session's last word
    assert told.body.startswith("La sous-session fille a fini son run 1 : done.")
    assert "C'est fait : 3 fichiers." in told.body and "`debussy session show --name fille`" in told.body


def test_a_session_owned_by_no_session_wakes_no_one_and_a_stopped_run_neither(world):
    lone = tell(world, "seule", "x", START)
    settle(world, lone)
    assert len(world.sessions.get("seule").messages) == 1
    mother = tell(world, "mere", "délègue", START)
    settle(world, mother)
    tell(world, "fille", "x", Start(owner="session:mere", cwd="/w"))
    world.sessions.stop("fille", reason="plus besoin")  # stopped on purpose: who stopped it knows
    world.sessions.sweep()
    assert len(world.sessions.get("mere").messages) == 1


def test_a_long_result_is_cut_in_what_the_owner_is_told(world):
    mother = tell(world, "mere", "délègue", START)
    settle(world, mother)
    child = tell(world, "fille", "x", Start(owner="session:mere", cwd="/w"))
    world.agent.finish(child.run, result="x" * 5000, rc=1, error=True)
    world.sessions.sweep()
    body = world.sessions.get("mere").messages[-1].body
    assert "a fini son run 1 : failed." in body and "…" in body and len(body) < 2500


# ---- stop and archive


def test_stop_interrupts_the_run_keeps_its_reason_and_the_session_stays(world):
    t = tell(world, "alpha", "x", START)
    s = world.sessions.stop("alpha", reason="fausse piste")
    assert s.killed == t.run and [r.run for r in world.agent.stopped] == [t.run]
    d = world.sessions.get("alpha")
    assert d.session.status == "stopped" and not d.session.archived
    assert (d.runs[0].status, d.runs[0].stop_reason) == ("stopped", "fausse piste")
    assert tell(world, "alpha", "reprends").outcome == "resumed"


def test_stopping_a_session_at_rest_kills_nothing(world):
    settle(world, tell(world, "a", "x", START))
    assert world.sessions.stop("a", reason="rien").killed == "" and not world.agent.stopped
    assert world.sessions.get("a").session.status == "done"


def test_archive_takes_it_out_of_the_lists_and_frees_its_name(world):
    t = tell(world, "alpha", "x", START)
    settle(world, t)
    a = world.sessions.archive("alpha", reason="fini")
    assert (a.session, a.name) == (t.session, "alpha") and a.archived_at
    assert world.sessions.list().sessions == []
    [v] = world.sessions.list(archived=None).sessions
    assert v.archived and v.archived_reason == "fini"
    assert [x.name for x in world.sessions.list(archived=True).sessions] == ["alpha"]
    new = tell(world, "alpha", "neuf", START)  # the name is free: a new session
    assert new.outcome == "started" and new.session != t.session


def test_retire_stops_what_runs_and_archives_every_session_of_these_owners_and_no_other(world):
    mine = Start(cwd="/w", model="sonnet", owner="ticket:12")
    running = tell(world, "running", "x", mine)
    resting = tell(world, "resting", "x", mine)
    settle(world, resting)
    other = tell(world, "other", "x", Start(cwd="/w", model="sonnet", owner="ticket:13"))
    assert world.sessions.retire(["ticket:12", "ticket:99"], reason="son carton est supprimé") == 2
    assert [r.run for r in world.agent.stopped] == [running.run]
    both = {v.name: v for v in world.sessions.list(archived=None).sessions}
    assert (both["running"].archived, both["running"].status, both["resting"].archived) == (True, "stopped", True)
    assert both["running"].archived_reason == "son carton est supprimé" and not both["other"].archived
    assert world.sessions.retire(["ticket:12"]) == 0  # idempotent: nothing left to retire
    assert world.sessions.retire([]) == 0 and not both["other"].archived  # none named is none, not all
    assert other.run not in [r.run for r in world.agent.stopped]


def test_retire_refuses_before_archiving_anything_when_a_run_cannot_be_stopped(world):
    mine = Start(cwd="/w", model="sonnet", owner="ticket:12")
    tell(world, "a", "x", mine)
    tell(world, "b", "x", mine)

    def stuck(ref):
        raise DomainError(Kind.REFUSED, "STUCK", "ne s'arrête pas")

    world.agent.kill = stuck
    with pytest.raises(DomainError):
        world.sessions.retire(["ticket:12"])
    assert not any(v.archived for v in world.sessions.list(archived=None).sessions)


def test_names_reads_sessions_by_their_ids_for_a_brick_that_shows_them(world):
    a, b = tell(world, "alpha", "x", START), tell(world, "beta", "x", START)
    world.sessions.archive("alpha")  # archived, it is still read by its name
    assert world.sessions.names([a.session, b.session, "id-gone"]) == {a.session: "alpha", b.session: "beta"}
    assert world.sessions.names([]) == {}


def test_an_archived_session_can_always_be_woken(world):
    t = tell(world, "alpha", "x", START)
    settle(world, t)
    world.sessions.archive("alpha")
    r = tell(world, "alpha", "encore")  # by its name, while no other session carries it
    assert (r.outcome, r.session, r.n) == ("resumed", t.session, 2)
    assert world.agent.launches[1][1] == t.session and world.sessions.get(t.session).session.archived  # same context, still archived
    settle(world, r)
    tell(world, "alpha", "autre", START)
    assert tell(world, t.session, "par son uuid").session == t.session


def test_archiving_stops_nothing_and_keeps_the_first_archiving(world):
    tell(world, "alpha", "x", START)
    first = world.sessions.archive("alpha", reason="premier")
    again = world.sessions.archive("alpha", reason="second")
    assert again.archived_at == first.archived_at and not world.agent.stopped
    assert world.sessions.get("alpha").session.archived_reason == "premier"
    assert world.sessions.get("alpha").session.status == "starting"


# ---- owner, requester, role


def test_the_director_owns_and_requests_what_he_starts(world):
    v = tell(world, "alpha", "x", START) and world.sessions.get("alpha").session
    assert (v.owner, v.requester) == ("director", "director")


def test_a_session_owns_and_requests_what_it_starts_and_speaks_as_itself(world):
    parent = tell(world, "parent", "x", START)
    tell(world, "child", "salut", START, caller=Caller("session", parent.session))
    d = world.sessions.get("child")
    assert (d.session.owner, d.session.requester, d.messages[0].sender) == (parent.session,) * 3
    assert (d.session.owner_name, d.session.requester_name, d.messages[0].sender_name) == ("parent",) * 3


def test_the_engine_starts_sessions_owned_by_external(world):
    tell(world, "auto", "x", START, caller=engine("schedule"))
    d = world.sessions.get("auto")
    assert (d.session.owner, d.session.requester, d.messages[0].sender) == ("external", "engine:schedule", "engine:schedule")


def test_an_owner_is_given_at_creation_and_differs_from_the_requester(world):
    o = tell(world, "leader", "x", Start(owner="ticket:12"))  # something of another brick: kept as given, never read
    tell(world, "builder", "x", Start(owner="session:leader"), caller=engine("x"))
    assert world.sessions.get("leader").session.owner == "ticket:12"
    b = world.sessions.get("builder").session
    assert (b.owner, b.owner_name, b.requester) == (o.session, "leader", "engine:x")
    assert [s.name for s in world.sessions.list(owner="ticket:12").sessions] == ["leader"]
    assert [s.name for s in world.sessions.list(owner="session:leader").sessions] == ["builder"]


def test_an_owner_must_be_a_word_and_a_ref_and_an_owner_session_must_exist(world):
    with pytest.raises(ValidationError):
        Start(owner="engine:sweep")
    with pytest.raises(ValidationError):
        Start(owner="ticket")
    assert kind_of(lambda: tell(world, "a", "x", Start(owner="session:ghost"))) == (Kind.NOT_FOUND, "OWNER")
    assert kind_of(lambda: world.sessions.list(owner="nobody")) == (Kind.INVALID, "OWNER")


def test_role_and_thread_are_recorded_at_creation_and_filter_the_list(world):
    tell(world, "a", "x", Start(role="checker", thread="fil-1"))
    tell(world, "b", "x", Start(thread="fil-2"))
    v = world.sessions.get("a").session
    assert (v.role, v.thread, v.model) == ("checker", "fil-1", "sonnet")
    assert [s.name for s in world.sessions.list(role="checker").sessions] == ["a"]
    assert [s.name for s in world.sessions.list(thread="fil-2").sessions] == ["b"]


# ---- reads


def test_addressing_by_uuid_and_uuid_prefix(world):
    t = tell(world, "alpha", "x", START)
    assert world.sessions.get(t.session[:4]).session.name == "alpha"
    assert kind_of(lambda: world.sessions.get("nope")) == (Kind.NOT_FOUND, "NOT_FOUND")
    settle(world, t)
    assert tell(world, t.session, "encore").outcome == "resumed"


def test_get_steps_come_from_the_last_run(world):
    t = tell(world, "alpha", "x", START)
    world.agent.say(t.run, "je regarde")
    assert [s.text for s in world.sessions.get("alpha", steps=5).steps] == ["je regarde"]
    assert world.sessions.get("alpha").steps == []


def test_get_waits_for_the_live_run_to_end(world):
    t = tell(world, "a", "x", START)
    assert world.sessions.get("a", wait_s=0.15).session.status == "running"  # timed out, still going
    world.agent.finish(t.run, result="fini")
    d = world.sessions.get("a", wait_s=2)
    assert d.session.status == "done" and d.runs[0].result == "fini"


def test_get_wait_on_a_session_at_rest_returns_at_once(world):
    tell(world, "a", "x", START)
    world.sessions.stop("a")
    assert world.sessions.get("a", wait_s=5).session.status == "stopped"


def test_list_filters_by_status_newest_first_and_limits(world):
    a = tell(world, "a", "x", START)
    tell(world, "b", "x", START)
    settle(world, a)
    assert [s.name for s in world.sessions.list().sessions] == ["b", "a"]
    assert [s.name for s in world.sessions.list(status="done").sessions] == ["a"]
    assert [s.name for s in world.sessions.list(limit=1).sessions] == ["b"]
    assert kind_of(lambda: world.sessions.list(status="sleeping")) == (Kind.INVALID, "STATUS")


def test_list_counts_runs_pending_and_capacity(world):
    tell(world, "a", "x", START)
    tell(world, "a", "y")
    s = world.sessions.list().sessions[0]
    assert (s.runs, s.pending) == (1, 1)
    c = world.sessions.list().capacity
    assert (c.running, c.cap, c.waiting, c.paused) == (1, 4, 1, False)


def test_capacity_alone_is_the_lists_capacity(world):
    tell(world, "a", "x", START)
    tell(world, "a", "y")
    assert world.sessions.capacity() == world.sessions.list().capacity


def test_find_gives_a_brick_above_the_sessions_it_asks_for_and_nothing_else(world):
    tell(world, "lead", "x", Start(owner="ticket:12", role="lead"))
    tell(world, "help", "x", Start(owner="ticket:12"))
    tell(world, "other", "x", Start(owner="ticket:13", role="lead"))
    tell(world, "old", "x", Start(owner="ticket:12", role="lead"))
    world.sessions.archive("old")
    assert [s.name for s in world.sessions.find(owner="ticket:12")] == ["help", "lead"]  # newest first, not archived
    assert [s.name for s in world.sessions.find(owner="ticket:12", archived=None)] == ["old", "help", "lead"]
    assert [s.name for s in world.sessions.find(role="lead")] == ["other", "lead"]
    assert [s.name for s in world.sessions.find(owner="ticket:12", role="lead", archived=None, limit=1)] == ["old"]
    assert [s.name for s in world.sessions.find(owner="session:lead")] == []
    assert kind_of(lambda: world.sessions.find(limit=-1)) == (Kind.INVALID, "PAGE")
    assert kind_of(lambda: world.sessions.find(owner="engine:x")) == (Kind.INVALID, "OWNER")


def test_sessions_started_in_the_same_second_are_listed_newest_first(world):
    ids = (f"id-{n}" for n in range(900, 0, -1))  # ids that go down while the sessions are created, as uuids follow no order
    world.sessions._new_id = lambda: next(ids)
    world.sessions._clock = lambda: "2026-11-08T11:00:00Z"
    for name in ("first", "second", "third"):
        tell(world, name, "x", Start(owner="ticket:12"))
    assert [s.name for s in world.sessions.find(owner="ticket:12")] == ["third", "second", "first"]
    assert [s.name for s in world.sessions.list().sessions] == ["third", "second", "first"]


def test_the_trail_records_what_happened(world):
    t = tell(world, "a", "x", START)
    settle(world, t)
    world.sessions.stop("a", reason="fin")
    world.sessions.archive("a", reason="rangé")
    verbs = [(e.verb, e.outcome, e.detail) for e in reversed(world.sessions.trail(t.session))]
    assert verbs == [("create", "ok", ""), ("tell", "ok", ""), ("settle", "done", ""), ("stop", "ok", "fin"), ("archive", "ok", "rangé")]


def acts(world, name):
    """The trail of a session, oldest first, as (actor, verb, outcome, run?)."""
    return [(e.actor, e.verb, e.outcome, bool(e.run)) for e in reversed(world.sessions.trail(name))]


def test_every_tell_outcome_leaves_one_line_with_its_run(world):
    small = type(world)(cap=1)
    a = tell(small, "a", "x", START)
    b = tell(small, "b", "y", START)  # held
    tell(small, "a", "z")  # queued
    assert acts(small, "a") == [("director", "create", "ok", False), ("director", "tell", "ok", True), ("director", "tell", "ok", True)]
    assert acts(small, "b") == [("director", "create", "ok", False), ("director", "tell", "ok", False)] and b.outcome == "held"
    small.agent.finish(a.run)
    small.sessions.sweep()  # settles a, delivers its queued message
    assert [(x[0], x[1]) for x in acts(small, "a")][3:] == [("engine:sweep", "settle"), ("engine:sweep", "deliver")]
    small.agent.finish(small.sessions.get("a").runs[-1].id)
    small.sessions.sweep()
    small.agent.finish(small.sessions.get("b").runs[-1].id)
    small.sessions.sweep()
    assert tell(small, "a", "again").outcome == "resumed" and acts(small, "a")[-1] == ("director", "tell", "ok", True)


def test_the_pass_writes_a_line_for_the_run_it_starts(world):
    small = type(world)(cap=1)
    a = tell(small, "a", "x", START)
    tell(small, "b", "y", START)  # held
    small.agent.finish(a.run)
    small.sessions.sweep()  # settles a, delivers b
    [first, *_] = small.sessions.trail("b")
    assert (first.verb, first.actor, first.actor_name, first.outcome) == ("deliver", "engine:sweep", "engine:sweep", "ok")
    assert first.run == small.sessions.get("b").runs[0].id
    assert [x.verb for x in small.sessions.trail("b")] == ["deliver", "tell", "create"]
    assert [x.verb for x in small.sessions.trail("a")][:1] == ["settle"]


def test_queued_messages_delivered_by_the_pass_are_on_the_trail(world):
    t = tell(world, "alpha", "un", START)
    tell(world, "alpha", "deux")
    world.agent.finish(t.run)
    world.sessions.sweep()
    assert [(x.verb, x.actor) for x in world.sessions.trail("alpha")][:2] == [("deliver", "engine:sweep"), ("settle", "engine:sweep")]


def test_the_trail_is_newest_first_limited_and_shows_parties(world):
    mother = tell(world, "mother", "x", START)
    tell(world, "kid", "y", Start(cwd="/w", owner="session:mother"))
    world.sessions.annotate("mother", "T", Caller("session", mother.session))
    [line, *_] = world.sessions.trail("mother")
    assert (line.verb, line.actor, line.actor_name, line.detail) == ("annotate", mother.session, "mother", "T")
    assert [x.verb for x in world.sessions.trail("mother", limit=2)] == ["annotate", "tell"]
    assert len(world.sessions.trail("mother", limit=0)) == 3
    assert kind_of(lambda: world.sessions.trail("mother", limit=-1)) == (Kind.INVALID, "PAGE")
    assert kind_of(lambda: world.sessions.trail("ghost")) == (Kind.NOT_FOUND, "NOT_FOUND")


def test_a_failed_launch_is_on_the_trail(world):
    world.agent.refuse = "no claude"
    t = tell(world, "alpha", "x", START)
    assert t.outcome == "held"
    assert [(x.verb, x.outcome) for x in world.sessions.trail("alpha")][:2] == [("launch", "failed"), ("tell", "ok")]


# ---- the request


def test_an_empty_text_is_refused_unless_the_tell_starts_a_session_with_instructions(world):
    assert kind_of(lambda: tell(world, "a", "", START)) == (Kind.INVALID, "TEXT")
    tell(world, "a", "x", START)
    assert kind_of(lambda: tell(world, "a", "")) == (Kind.INVALID, "TEXT")
    assert kind_of(lambda: tell(world, "a", "", Start(cwd="/w", instructions="ignorée"))) == (Kind.REFUSED, "EXISTS")
    assert tell(world, "b", "", Start(cwd="/w", instructions="Tu fais b.")).outcome == "started"
    assert world.agent.launches[-1][0].prompt == "Tu fais b."


def test_a_text_of_whitespace_is_as_empty_as_none(world):
    assert kind_of(lambda: tell(world, "a", "  \n\t ", START)) == (Kind.INVALID, "TEXT")
    tell(world, "a", "x", START)
    assert kind_of(lambda: tell(world, "a", "   ")) == (Kind.INVALID, "TEXT")
    assert tell(world, "b", "  ", Start(cwd="/w", instructions="Tu fais b.")).outcome == "started"
    assert world.agent.launches[-1][0].prompt == "Tu fais b."  # the blank text is not said after the instructions


def test_a_session_started_without_a_name_gets_a_unique_one(world):
    a = tell(world, "", "un", START)
    b = tell(world, "", "deux", START)
    assert a.name.startswith("session-") and b.name.startswith("session-") and a.name != b.name
    assert world.sessions.get(a.name).session.id == a.session


def test_no_name_and_nothing_to_start_it_with_is_invalid(world):
    assert kind_of(lambda: tell(world, "", "x")) == (Kind.INVALID, "NAME") and not world.agent.launches


def test_the_effort_is_kept_and_reaches_the_run(world):
    tell(world, "alpha", "x", Start(cwd="/w", model="opus", effort="high"))
    assert world.agent.launches[0][0].effort == "high" and world.sessions.get("alpha").session.effort == "high"


def test_no_effort_is_the_claude_default(world):
    tell(world, "alpha", "x", START)
    assert world.agent.launches[0][0].effort == "" and world.sessions.get("alpha").session.effort == ""


def test_each_harness_says_its_default_model(world):
    """What an agent of a harness runs on when its file names no model: the instance's for Claude Code, none for Vibe (the instance's
    default is a Claude alias, never given to another CLI)."""
    assert [(h.harness, h.model) for h in world.sessions.harnesses()] == [("claude", "sonnet"), ("vibe", "")]


def test_the_harnesses_say_why_one_cannot_launch(world):
    world.agent.unready("vibe", "Mistral Vibe n'est pas connecté : sa clé manque.")
    assert [(h.harness, h.why) for h in world.sessions.harnesses()] == [
        ("claude", ""),
        ("vibe", "Mistral Vibe n'est pas connecté : sa clé manque."),
    ]


def test_the_launch_arguments_are_kept_and_given_to_every_run_unread(world):
    first = tell(world, "alpha", "x", Start(cwd="/w", args=["--agent", "lead", "--append-system-prompt", "Tu es Ravel."]))
    settle(world, first)
    tell(world, "alpha", "et ensuite ?")
    assert [launch.args for launch, _ in world.agent.launches] == [("--agent", "lead", "--append-system-prompt", "Tu es Ravel.")] * 2


def test_a_session_started_without_launch_arguments_gives_none(world):
    tell(world, "alpha", "x", START)
    assert world.agent.launches[0][0].args == ()


def test_an_unknown_effort_is_a_validation_error():
    with pytest.raises(ValidationError):
        Start.model_validate({"effort": "enormous"})


# ---- trace: what the runs did, added up


def test_get_reads_no_stream_trace_does(world):
    t = tell(world, "alpha", "x", START)
    world.agent.call(t.run, "Read", "/w/a.py")
    seen: list[str] = []
    observe = world.agent.observe

    def watching(ref, steps=0):
        seen.append(ref.run)
        return observe(ref, steps)

    world.agent.observe = watching
    world.sessions.get("alpha")
    assert seen == []  # cheap: the ledger only
    assert (step := world.sessions.trace("alpha").runs[0].steps[0]).tool is not None and step.tool.name == "Read" and seen == [t.run]


def test_trace_and_get_tell_the_runner_the_transcript_its_end_found(world):
    t = tell(world, "alpha", "x", START)
    world.agent.transcript(t.run, "local:cd/projects/p/alpha.jsonl")
    world.agent.finish(t.run)
    world.sessions.sweep()
    told: list[str | None] = []
    observe = world.agent.observe

    def watching(ref, steps=0):
        told.append(ref.transcript)
        return observe(ref, steps)

    world.agent.observe = watching
    world.sessions.trace("alpha")
    world.sessions.get("alpha", steps=5)
    assert told == ["local:cd/projects/p/alpha.jsonl"] * 2  # what the ledger keeps: the runner does not look for it again


def test_a_transcript_is_kept_as_the_key_the_runner_gave(world):
    t = tell(world, "alpha", "x", START)
    world.agent.transcript(t.run, "runtime:claude/p/alpha.jsonl")
    world.agent.finish(t.run)
    world.sessions.sweep()
    assert world.ledger.db.execute("SELECT transcript FROM runs WHERE id = ?", (t.run,)).fetchone()[0] == "runtime:claude/p/alpha.jsonl"


def test_trace_is_read_with_the_lock_released(world):
    t = tell(world, "alpha", "x", START)
    held: list[bool] = []
    observe = world.agent.observe

    def watching(ref, steps=0):
        held.append(not world.lock_free())  # what another thread sees: may it take the lock while the runner is read?
        return observe(ref, steps)

    world.agent.observe = watching
    world.sessions.trace("alpha")
    world.sessions.get("alpha", steps=3)
    world.agent.finish(t.run)
    world.sessions.sweep()
    assert held and not any(held)


def test_a_process_is_launched_and_killed_with_the_lock_released(world):
    small = type(world)(cap=1)
    calls: list[tuple[str, bool]] = []  # each call to the runner, and whether another thread could take the lock meanwhile

    def watched(verb, fn):
        def call(*args):
            calls.append((verb, small.lock_free()))
            return fn(*args)

        return call

    for verb in ("launch", "send", "kill"):
        setattr(small.agent, verb, watched(verb, getattr(small.agent, verb)))
    tell(small, "a", "x", START)  # launched after its commit
    tell(small, "b", "y", START)  # held by the cap
    small.sessions.stop("a")  # killed after its commit
    small.sessions.sweep()  # b delivered by the pass, launched after its commit
    small.sessions.stop("b")
    small.agent.refuse = "down"
    tell(small, "a", "z")  # a resumed, its failure written once the runner has answered
    assert calls == [("launch", True), ("kill", True), ("launch", True), ("kill", True), ("send", True)]


def test_trace_gives_each_run_its_tools_and_the_session_what_they_add_up_to(world):
    t1 = tell(world, "alpha", "un", START)
    world.agent.init(t1.run, mode="bypassPermissions", servers=(("github", "connected"),))
    world.agent.say(t1.run, "je lis")
    world.agent.call(t1.run, "Skill", "tdd", skill="tdd")
    world.agent.call(t1.run, "Read", "/w/a.py", output="42 lignes")
    world.agent.edit(t1.run, "/w/a.py", "x = 1\n", "x = 2\n")
    world.agent.usage(t1.run, used=50_000, window=200_000)
    world.agent.finish(t1.run, result="fait", cost=0.5)
    world.sessions.sweep()
    t2 = tell(world, "alpha", "deux")
    world.agent.call(t2.run, "mcp__github__get_me", "x")
    world.agent.edit(t2.run, "/w/new.py", "", "a\nb\n")
    world.agent.usage(t2.run, used=80_000, window=200_000)

    d = world.sessions.trace("alpha")
    assert d.session == t1.session and [r.n for r in d.runs] == [1, 2]
    steps = [(s.say, s.tool and (s.tool.name, s.tool.output)) for s in d.runs[0].steps]
    assert steps == [("je lis", None), ("", ("Skill", "")), ("", ("Read", "42 lignes")), ("", ("Edit", ""))]  # as they came
    assert [s.tool.name for s in d.runs[1].steps if s.tool] == ["mcp__github__get_me", "Edit"]
    assert {c.path: (c.kind, c.added, c.removed, c.run) for c in d.changes} == {
        "/w/a.py": ("edit", 1, 1, 1),
        "/w/new.py": ("write", 2, 0, 2),
    }
    assert [(s.name, s.count, s.runs) for s in d.skills] == [("tdd", 1, [1])]
    assert [(c.name, c.status, c.calls) for c in d.connectors] == [("github", "connected", 1)]
    assert (
        d.access is not None
        and d.access.mode == "bypassPermissions"
        and {t.name: t.uses for t in d.access.tools} == {"Skill": 1, "Read": 1, "Edit": 2, "mcp__github__get_me": 1}
    )
    assert d.context is not None and (d.context.used, d.context.window) == (80_000, 200_000)


def test_a_trace_read_on_some_runs_holds_only_their_steps_skills_and_counts(world):
    t1 = tell(world, "alpha", "un", START)
    world.agent.call(t1.run, "Skill", "tdd", skill="tdd")
    world.agent.call(t1.run, "Skill", "tdd", skill="tdd")
    world.agent.call(t1.run, "Read", "/w/a.py", output="x")
    world.agent.finish(t1.run, result="fait", cost=0.5)
    world.sessions.sweep()
    t2 = tell(world, "alpha", "deux")
    world.agent.call(t2.run, "Skill", "tdd", skill="tdd")
    world.agent.call(t2.run, "Bash", "ls")

    d = world.sessions.trace("alpha", runs={t1.run})
    assert [r.id for r in d.runs] == [t1.run]
    assert [(s.name, s.count, s.runs) for s in d.skills] == [("tdd", 2, [1])]
    assert d.access is not None and {t.name: t.uses for t in d.access.tools} == {"Skill": 2, "Read": 1}
    whole = world.sessions.trace("alpha")
    assert [(s.name, s.count, s.runs) for s in whole.skills] == [("tdd", 3, [1, 2])]
    assert world.sessions.trace("alpha", runs=set()).runs == []


def _said_between(world, run, name, given, output):
    """A call whose result comes after something the run said: what a run does while a tool works."""
    world.agent._write(
        run, {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "late", "name": name, "input": given}]}}
    )
    world.agent._write(run, {"type": "assistant", "message": {"content": [{"type": "text", "text": "j'attends"}]}})
    world.agent._write(run, {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "late", "content": output}]}})


@pytest.mark.proves("341:C6")
def test_verbatim_gives_every_input_and_output_whole_in_order_with_what_each_run_read_and_its_result(world):
    t1 = tell(world, "alpha", "premier mot", START)
    world.agent.say(t1.run, "s" * 3100)
    world.agent.write(t1.run, "/w/big.py", "w" * 5000, output="o" * 7412)
    world.agent.finish(t1.run, result="r" * 2500, cost=0.1)
    world.sessions.sweep()
    t2 = tell(world, "alpha", "second mot")
    world.agent.call(t2.run, "Read", "/w/a.py", output="42 lignes")

    v = world.sessions.verbatim("alpha")
    assert v.session == t1.session and [(r.n, r.id, r.read) for r in v.runs] == [(1, t1.run, True), (2, t2.run, True)]
    first, second = v.runs
    assert [m.body for m in first.told] == ["premier mot"] and [m.body for m in second.told] == ["second mot"]
    assert [(s.i, s.say) for s in first.steps if not s.tool] == [(0, "s" * 3100)]
    big = first.steps[1].tool
    assert first.steps[1].i == 1 and big is not None
    assert (big.name, big.input, big.output) == ("Write", {"file_path": "/w/big.py", "content": "w" * 5000}, "o" * 7412)
    assert first.result == "r" * 2500 and second.result == ""
    assert second.steps[0].tool is not None and second.steps[0].tool.input == {"file_path": "/w/a.py"}


def test_verbatim_of_one_step_is_the_step_trace_places_there_and_leaves_out_what_the_run_told_and_its_result(world):
    t = tell(world, "alpha", "x", START)
    world.agent.say(t.run, "d'abord")
    _said_between(world, t.run, "Bash", {"command": "ls", "description": "d" * 400}, "sortie")
    world.agent.call(t.run, "Read", "/w/a.py", output="fin")
    world.agent.finish(t.run, result="fait", cost=0.1)

    placed = [(s.say, s.tool and s.tool.name) for s in world.sessions.trace("alpha").runs[0].steps]
    assert placed == [("d'abord", None), ("", "Bash"), ("j'attends", None), ("", "Read")]
    for i, (say, tool) in enumerate(placed):
        [r] = world.sessions.verbatim("alpha", run=1, step=i).runs
        [s] = r.steps
        assert (s.i, s.say, s.tool and s.tool.name) == (i, say, tool)
        assert r.told == [] and r.result == ""
    [r] = world.sessions.verbatim("alpha", run=1, step=1).runs
    assert r.steps[0].tool is not None and r.steps[0].tool.output == "sortie" and r.steps[0].tool.input["description"] == "d" * 400


def test_verbatim_refuses_a_step_without_a_run_and_does_not_find_what_is_not_there(world):
    tell(world, "alpha", "x", START)
    with pytest.raises(DomainError) as e:
        world.sessions.verbatim("alpha", step=0)
    assert e.value.kind is Kind.INVALID
    for key, run, step in [("nope", None, None), ("alpha", 9, None), ("alpha", 1, 5)]:
        world.agent.call(world.sessions.get("alpha").runs[0].id, "Read", "/w/a.py")
        with pytest.raises(DomainError) as e:
            world.sessions.verbatim(key, run=run, step=step)
        assert e.value.kind is Kind.NOT_FOUND


def test_verbatim_of_a_run_whose_stream_is_gone_says_it_was_not_read(world):
    t = tell(world, "alpha", "x", START)
    world.agent.call(t.run, "Read", "/w/a.py")
    world.agent.verbatim = lambda ref: None
    [r] = world.sessions.verbatim("alpha").runs
    assert (r.read, r.steps) == (False, []) and [m.body for m in r.told] == ["x"]


def test_verbatim_reads_the_stream_again_at_each_call(world):
    t = tell(world, "alpha", "x", START)
    world.agent.say(t.run, "un")
    assert [s.say for s in world.sessions.verbatim("alpha").runs[0].steps] == ["un"]
    world.agent.say(t.run, "deux")
    assert [s.say for s in world.sessions.verbatim("alpha").runs[0].steps] == ["un", "deux"]


def test_verbatim_is_read_with_the_lock_released(world):
    t = tell(world, "alpha", "x", START)
    world.agent.say(t.run, "un")
    verbatim = world.agent.verbatim
    held: list[bool] = []

    def watching(ref):
        held.append(not world.lock_free())
        return verbatim(ref)

    world.agent.verbatim = watching
    world.sessions.verbatim("alpha")
    assert held == [False]


def test_the_trace_of_runs_that_did_nothing_yet_is_empty(world):
    d = world.sessions.trace(tell(world, "", "x", Start(cwd="/w")).name)
    assert d.changes == [] and d.skills == [] and d.context is None and d.access is None


def test_the_trace_says_the_folder_the_session_works_in_and_asks_nothing_of_it(world):
    tell(world, "alpha", "x", Start(cwd="/not/a/repo"))
    assert world.sessions.trace("alpha").cwd == "/not/a/repo"


# ---- list: a page, a search, status groups, and how many there are


def test_list_pages_and_says_how_many_there_are(world):
    for n in "abcde":
        tell(world, n, "x", START)
    page = world.sessions.list(limit=2, offset=2)
    assert [s.name for s in page.sessions] == ["c", "b"] and page.total == 5
    assert world.sessions.list().total == 5 and world.sessions.list(limit=2).total == 5
    assert kind_of(lambda: world.sessions.list(limit=-1)) == (Kind.INVALID, "PAGE")
    assert kind_of(lambda: world.sessions.list(offset=-1)) == (Kind.INVALID, "PAGE")


def test_list_searches_and_total_counts_the_matches(world):
    tell(world, "alpha", "x", Start(cwd="/work/garden"))
    tell(world, "beta", "x", START)
    found = world.sessions.list(query="garden")
    assert [s.name for s in found.sessions] == ["alpha"] and found.total == 1


def test_list_finds_a_session_by_the_path_the_views_show(world):
    runtime = world.folder.parent / "runtime"
    tell(world, "alpha", "x", Start(cwd=str(runtime / "work/garden"), model="sonnet"))
    tell(world, "beta", "x", Start(cwd="/srv/clone", model="sonnet"))
    tell(world, "gamma", "x", START)
    assert [s.name for s in world.sessions.list(query=str(runtime / "work/gar")).sessions] == ["alpha"]
    assert [s.name for s in world.sessions.list(query="/srv/cl").sessions] == ["beta"]
    assert world.sessions.list(query="/srv/cl").total == 1
    assert [s.name for s in world.sessions.list(query="runtime:work").sessions] == ["alpha"]  # the key stays searchable


def test_list_status_is_a_status_or_a_group(world):
    a = tell(world, "a", "x", START)
    tell(world, "b", "x", START)
    c = tell(world, "c", "x", START)
    settle(world, a)
    world.sessions.stop("c")
    world.agent.finish(c.run)  # c was stopped: it stays stopped
    assert sorted(s.name for s in world.sessions.list(status="ongoing").sessions) == ["b"]
    assert sorted(s.name for s in world.sessions.list(status="ended").sessions) == ["a", "c"]
    assert world.sessions.list(status="ended").total == 2
    assert [s.name for s in world.sessions.list(status="done").sessions] == ["a"]


# ---- list: the roots and their sub-sessions, an order, the state of the sessions


def test_list_roots_keeps_the_sessions_no_session_owns_and_each_says_how_many_sub_sessions_it_has(world):
    tell(world, "root", "x", START)
    tell(world, "sub", "x", Start(owner="session:root"))
    tell(world, "subsub", "x", Start(owner="session:sub"))
    tell(world, "other", "x", Start(owner="ticket:12"))
    roots = world.sessions.list(roots=True)
    assert [s.name for s in roots.sessions] == ["other", "root"] and roots.total == 2
    assert {s.name: s.sub_sessions for s in world.sessions.list().sessions} == {"other": 0, "subsub": 0, "sub": 1, "root": 1}
    assert [s.name for s in world.sessions.list(owner="session:root").sessions] == ["sub"]


def test_each_session_says_what_its_tree_does_and_costs(world):
    root = tell(world, "root", "x", START)
    sub = tell(world, "sub", "x", Start(owner="session:root"))
    subsub = tell(world, "subsub", "x", Start(owner="session:sub"))
    world.agent.finish(root.run, cost=1.0)
    world.agent.finish(sub.run, cost=0.25)
    world.agent.spend(subsub.run, 0.5)
    world.sessions.sweep()
    world.sessions.archive("sub")  # archived, it still counts: what it cost was spent for the tree
    trees = {s.name: (s.tree_active, s.tree_cost_usd) for s in world.sessions.list(archived=None).sessions}
    assert trees == {"root": (1, 1.75), "sub": (1, 0.75), "subsub": (0, 0.5)}  # subsub runs: it is active below root and sub
    assert (world.sessions.get("root").session.tree_active, world.sessions.get("subsub").session.tree_cost_usd) == (1, 0.5)


def test_each_session_says_how_many_sessions_below_it_wait_for_a_place(world):
    small = type(world)(cap=1)
    tell(small, "root", "x", START)  # takes the only place
    tell(small, "sub", "x", Start(owner="session:root"))  # held
    tell(small, "subsub", "x", Start(owner="session:sub"))  # held, two levels below root
    small.sessions.archive("sub")  # archived, its message still waits: it counts
    pending = {s.name: s.tree_pending for s in small.sessions.list(archived=None).sessions}
    assert pending == {"root": 2, "sub": 1, "subsub": 0}  # a session does not count for itself: root runs, nothing pends below subsub
    assert small.sessions.get("root").session.tree_pending == 2


def test_a_message_waiting_below_counts_once_whatever_the_branch_or_the_run_and_a_delivered_one_not(world):
    tell(world, "root", "x", START)
    tell(world, "left", "x", Start(owner="session:root"))  # runs: its first message is delivered
    tell(world, "right", "x", Start(owner="session:root"))  # runs, delivered
    tell(world, "left", "encore")  # runs and a second message waits for its next run
    tell(world, "leaf", "x", Start(owner="session:right"))  # runs, delivered
    pending = {s.name: s.tree_pending for s in world.sessions.list(archived=None).sessions}
    assert pending == {"root": 1, "left": 0, "right": 0, "leaf": 0}  # a delivered message waits for nothing; two branches, one waits
    left = world.sessions.get("root").session
    assert (left.tree_pending, left.tree_active) == (1, 3)  # left runs and counts in both: `tree_active` is the runs, not the waits


def test_find_by_several_owners_keeps_the_sessions_of_any_of_them(world):
    tell(world, "a", "x", Start(owner="ticket:1"))
    tell(world, "b", "x", Start(owner="ticket:2"))
    tell(world, "c", "x", Start(owner="ticket:3"))
    tell(world, "d", "x", START)
    tell(world, "e", "x", Start(owner="session:d"))
    found = world.sessions.find(owners=["ticket:1", "ticket:3", "session:d"])
    assert sorted(s.name for s in found) == ["a", "c", "e"]
    assert kind_of(lambda: world.sessions.find(owners=["nobody:"])) == (Kind.INVALID, "OWNER")


def test_find_by_more_owners_than_a_query_may_chain_keeps_the_sessions_of_any_of_them(world):
    tell(world, "a", "x", Start(owner="ticket:1"))
    tell(world, "b", "x", Start(owner="ticket:1000"))
    tell(world, "c", "x", Start(owner="ticket:1001"))
    found = world.sessions.find(owners=[f"ticket:{n}" for n in range(1001)])  # SQLite refuses a chain of more than 1000 ORs
    assert [s.name for s in found] == ["b", "a"]


def test_an_archived_sub_session_is_not_counted(world):
    tell(world, "root", "x", START)
    tell(world, "sub", "x", Start(owner="session:root"))
    world.sessions.archive("sub")
    assert world.sessions.list(roots=True).sessions[0].sub_sessions == 0


def test_list_sorts_by_start_cost_status_or_name_either_way(world):
    a, b = tell(world, "a", "x", START), tell(world, "b", "x", START)
    tell(world, "c", "x", START)
    world.agent.finish(a.run, cost=2.0)
    world.agent.finish(b.run, cost=0.5, error=True)
    world.sessions.sweep()

    def names(**kw):
        return [s.name for s in world.sessions.list(**kw).sessions]

    assert names() == names(sort="started") == ["c", "b", "a"]  # newest first
    assert names(sort="started", asc=True) == ["a", "b", "c"]
    assert names(sort="cost") == ["a", "b", "c"] and names(sort="cost", asc=True) == ["c", "b", "a"]
    assert names(sort="name", asc=True) == ["a", "b", "c"]
    assert names(sort="status") == ["c", "b", "a"]  # what runs, then what failed, then what is done
    assert names(sort="status", asc=True) == ["a", "b", "c"]
    assert kind_of(lambda: world.sessions.list(sort="size")) == (Kind.INVALID, "SORT")


def test_list_sums_up_the_sessions_by_status_and_what_was_spent_whatever_the_page(world):
    a = tell(world, "a", "x", START)
    tell(world, "b", "x", START)
    tell(world, "gone", "x", START)
    world.agent.finish(a.run, cost=1.5)
    world.sessions.sweep()
    world.sessions.archive("gone")
    summary = world.sessions.list(status="done", limit=1).summary
    assert summary.statuses == {"done": 1, "running": 1}  # the archived ones are left out
    assert summary.spent_day == summary.spent_week == 1.5


def test_names_gives_each_session_by_id_its_name_and_leaves_out_the_unknown(world):
    a = tell(world, "alpha", "un", START)
    b = tell(world, "beta", "deux", START)
    world.sessions.archive("beta", DIRECTOR)
    assert world.sessions.names([a.session, b.session, "id-inconnu"]) == {a.session: "alpha", b.session: "beta"}
    assert world.sessions.names([]) == {}


def test_the_pass_serves_what_waits_in_the_order_a_brick_above_ranks_it_the_oldest_first_among_equals(world):
    small = type(world)(cap=1)
    running = tell(small, "running", "x", START)
    for name, owner in (("old", "ticket:1"), ("urgent", "team:a"), ("other", "ticket:2")):
        tell(small, name, "y", Start(cwd="/w", model="sonnet", owner=owner))
    ranks = {"ticket:1": (1,), "team:a": (0,), "ticket:2": (1,)}
    asked = []

    def rank(owner, role):
        asked.append((owner, role))
        return ranks[owner]

    small.agent.finish(running.run)
    assert small.sessions.sweep(rank).delivered == 1
    assert small.sessions.get("urgent").session.status == "starting" and small.sessions.get("old").session.status == "held"
    assert {owner for owner, _ in asked} == set(ranks)
    small.agent.finish(small.sessions.get("urgent").runs[-1].id)
    small.sessions.sweep(rank)
    assert small.sessions.get("old").session.status == "starting"  # equal ranks: the older of the two


# ---- the context: how full it is, kept at the end of each run for a cheap read


def test_a_run_s_end_keeps_how_full_the_context_is_and_the_session_shows_it(world):
    t1 = tell(world, "alpha", "un", START)
    world.agent.init(t1.run, model="claude-opus-x")
    world.agent.usage(t1.run, used=50_000, window=200_000)
    world.sessions.sweep()
    assert world.sessions.get("alpha").session.context is None  # a run going: kept at its end
    settle(world, t1)
    c = world.sessions.get("alpha").session.context
    assert c is not None and (c.used, c.window, c.model, c.share, c.level) == (50_000, 200_000, "claude-opus-x", 0.25, "ok")
    assert world.store.session("alpha").context_used == 50_000  # in the ledger: read with no stream

    t2 = tell(world, "alpha", "deux")
    world.agent.usage(t2.run, used=150_000)  # lost before its `result`: no window, the same model's holds
    world.agent.vanish(t2.run)
    world.sessions.sweep()
    c = world.sessions.find(owner="director")[0].context
    assert c is not None and (c.used, c.window, c.share, c.level) == (150_000, 200_000, 0.75, "warn")

    t3 = tell(world, "alpha", "trois")
    settle(world, t3)  # a run that reported no usage changes nothing
    c = world.sessions.get("alpha").session.context
    assert c is not None and c.used == 150_000


def test_a_session_whose_model_said_no_window_and_is_unknown_has_no_share(world):
    t = tell(world, "alpha", "un", START)
    world.agent.usage(t.run, used=20_000)
    settle(world, t)
    s = world.store.session("alpha")
    assert (s.context_used, s.context_window) == (20_000, 0)  # kept as said
    c = world.sessions.get("alpha").session.context
    assert c is not None and (c.window, c.share, c.level) == (0, None, "unknown")


def test_a_run_lost_before_its_result_is_judged_on_the_window_of_the_model_served_and_writes_none(world):
    t = tell(world, "alpha", "un", START)
    world.agent.init(t.run, model="claude-sonnet-5-5")
    world.agent.usage(t.run, used=143_000)  # no window said, and the run vanishes before its `result`
    world.agent.vanish(t.run)
    world.sessions.sweep()
    c = world.sessions.get("alpha").session.context
    assert c is not None and (c.window, round(c.share, 2), c.level) == (1_000_000, 0.14, "ok")
    assert world.store.session("alpha").context_window == 0  # the table is read, never written


# ---- awaits: the agent spoke last, and nothing is left to read


def test_a_session_awaits_the_director_once_its_run_has_said_something_and_nothing_waits(world):
    t = tell(world, "alpha", "un", START)
    assert not world.sessions.get("alpha").session.awaits  # it runs
    settle(world, t, result="voici ma réponse", cost=0.1)
    assert world.sessions.get("alpha").session.awaits
    assert [s.awaits for s in world.sessions.list().sessions] == [True]
    tell(world, "alpha", "merci")
    assert not world.sessions.get("alpha").session.awaits  # the Director answered: it runs again


def test_a_session_that_said_nothing_or_failed_awaits_nothing(world):
    t = tell(world, "alpha", "un", START)
    settle(world, t, result="", cost=0.1)
    assert not world.sessions.get("alpha").session.awaits
    u = tell(world, "beta", "un", START)
    settle(world, u, result="boum", error=True, rc=1)
    assert world.sessions.get("beta").session.status == "failed" and not world.sessions.get("beta").session.awaits


# ---- a session is born at a runner and keeps it (ADR 0106, T4.2a)


def test_a_tell_to_an_unknown_runner_is_refused_and_one_to_a_retired_runner_too(world):
    assert kind_of(lambda: tell(world, "alpha", "x", Start(cwd="/w", runner="nope"))) == (Kind.NOT_FOUND, "RUNNER")
    first = world.runners.join("jc", "laptop").id
    world.runners.join("jc", "desktop")  # another folder: the first is retired
    assert kind_of(lambda: tell(world, "beta", "x", Start(cwd="/w", runner=first))) == (Kind.REFUSED, "RETIRED")
    assert world.agent.launches == [] and world.sessions.list().sessions == []


def test_a_session_born_at_a_runner_keeps_it_and_its_relief_too(world):
    from debussy.session import LaunchTerms

    runner = world.runners.join("jc", "laptop").id
    world.sessions._terms = lambda owner, role: LaunchTerms(at=0.7)
    first = world.sessions.tell(
        Tell(owner="ticket:7", role="lead", name="s", text="go", start=Start(cwd="runtime:work/7", runner=runner)), DIRECTOR
    )
    assert world.sessions.get("s").session.runner == runner
    world.agent.usage(first.run, used=170_000, window=200_000)
    world.agent.finish(first.run)
    world.sessions.sweep()
    world.sessions.tell(Tell(owner="ticket:7", role="lead", name="s", text="encore"), DIRECTOR)
    heirs = [s for s in world.sessions.list(owner="ticket:7").sessions if s.archived_at is None]
    assert [s.runner for s in heirs] == [runner]  # the relief is a new session, at the same runner


def test_a_session_off_the_hub_may_not_work_at_a_local_or_instance_place(world):
    runner = world.runners.join("jc", "laptop").id
    world.sessions._roots["instance"] = "/srv/instance"
    for cwd in ("local:srv/clone", "instance:repo", "/srv/clone"):
        with pytest.raises(DomainError) as e:
            tell(world, "alpha", "x", Start(cwd=cwd, runner=runner))
        assert (e.value.kind, e.value.code) == (Kind.INVALID, "PLACE") and "atelier" in e.value.why
    tell(world, "alpha", "x", Start(cwd="runtime:work/1", runner=runner))
    assert world.sessions.get("alpha").session.cwd and world.sessions.get("alpha").session.runner == runner


def test_a_run_for_a_runner_is_never_launched_on_this_machine(world):
    from debussy.session.harnesses import Harnesses

    runner = world.runners.join("jc", "laptop").id
    world.sessions._runner = Harnesses([world.agent])
    tell(world, "alpha", "bonjour", Start(cwd="runtime:work/1", runner=runner))
    detail = world.sessions.get("alpha")
    assert world.agent.launches == []
    assert detail.runs[0].status == "failed" and "pas encore joignable" in detail.runs[0].result
    assert [m.state for m in detail.messages] == ["pending"]  # its messages wait


def test_a_session_without_runner_is_the_hub_s(world):
    tell(world, "alpha", "x", START)
    assert world.sessions.get("alpha").session.runner == "" and len(world.agent.launches) == 1


# ---- the cap and the limits count the hub's runs only (ADR 0106, T4.2a)


def at_a_runner(w, told):
    """A live run that belongs to a runner: the session of a run the hub launched, moved there by the store."""
    runner = w.runners.join("jc", "laptop").id
    w.store.save_session(replace(w.store.session(told.session), runner=runner))
    return runner


def test_a_run_at_a_runner_takes_no_place_under_the_hub_s_cap(world):
    small = type(world)(cap=1)
    at_a_runner(small, tell(small, "far", "x", START))
    near = tell(small, "near", "y", START)
    assert near.outcome == "started" and small.sessions.list().capacity.running == 1  # the hub's run alone


def test_the_hub_s_rate_limits_ignore_the_runs_of_a_runner(world):
    from debussy.session import RateWindowView

    far = tell(world, "far", "x", START)
    world.agent.rate_limits(far.run, RateWindowView(kind="five_hour", used=0.2, resets_at="2026-11-09T15:00:00Z", status="allowed"))
    world.sessions.sweep()
    assert world.sessions.rate_limits() is not None
    at_a_runner(world, far)
    assert world.sessions.rate_limits() is None


def join_with_cap(w, login, cap):
    """A runner of `login`'s whose cap is `cap`, set by its own Director."""
    from debussy.kernel.caller import director
    from debussy.session import SetCeilings

    runner = w.runners.join(login, f"{login}-laptop").id
    w.sessions.set_ceilings(SetCeilings(runner=runner, cap=cap), director(login))
    return runner


def test_two_runners_with_a_cap_of_one_start_one_run_each(world):
    small = type(world)(cap=1)
    a, b = join_with_cap(small, "jc", 1), join_with_cap(small, "ana", 1)
    first = tell(small, "at-a", "x", Start(cwd="runtime:work/1", runner=a))
    second = tell(small, "at-b", "y", Start(cwd="runtime:work/1", runner=b))
    hub = tell(small, "at-hub", "z", START)
    assert [t.outcome for t in (first, second, hub)] == ["started"] * 3
    assert [small.sessions.capacity(r).running for r in (a, b, "")] == [1, 1, 1]


def test_a_third_run_at_a_runner_waits_on_its_runner_alone(world):
    small = type(world)(cap=1)
    a, b = join_with_cap(small, "jc", 1), join_with_cap(small, "ana", 1)
    tell(small, "at-a", "x", Start(cwd="runtime:work/1", runner=a))
    third = tell(small, "at-a-too", "y", Start(cwd="runtime:work/1", runner=a))
    assert third.outcome == "held" and "en attente d'une place" in third.why
    assert tell(small, "at-b", "z", Start(cwd="runtime:work/1", runner=b)).outcome == "started"
    assert small.sessions.capacity(a).waiting == 1 and small.sessions.capacity(b).waiting == 0


def test_a_budget_reached_at_a_runner_holds_no_run_of_the_hub(world):
    from debussy.kernel.caller import director
    from debussy.session import SetCeilings

    a = join_with_cap(world, "jc", 4)
    far = tell(world, "far", "x", Start(cwd="runtime:work/1", runner=a))
    settle(world, far, cost=0.5)
    world.sessions.set_ceilings(SetCeilings(runner=a, budget_usd=0.25), director("jc"))
    assert world.sessions.ceilings(a).spent == 0.5 and world.sessions.capacity(a).budget_held
    assert tell(world, "far2", "y", Start(cwd="runtime:work/1", runner=a)).outcome == "held"
    assert world.sessions.ceilings().spent == 0.0 and tell(world, "near", "z", START).outcome == "started"


def test_the_hub_s_pace_holds_no_session_at_a_runner(tmp_path):
    from debussy.runners import wire as wire_runners

    ledger = open_ledger(":memory:")
    registry = wire_runners(ledger, tmp_path)
    asked: list[str] = []

    def pace(runner):
        asked.append(runner)
        return "quota fermé" if runner == "" else ""

    sessions = Sessions(
        ledger,
        FakeAgent(),
        media=tmp_path,
        roots={"runtime": tmp_path},
        runners=registry,
        pace=pace,
    )
    runner = registry.join("jc", "laptop").id
    assert tell_at(sessions, "near", START).outcome == "held"  # the Hub's quota holds the Hub's sessions
    far = tell_at(sessions, "far", Start(cwd="runtime:work/1", runner=runner))
    assert far.outcome == "started" and runner in asked  # and holds no session at a runner: the pace asked was its own
    assert sessions.capacity().pace_held == "quota fermé" and sessions.capacity(runner).pace_held == ""


def tell_at(sessions, name, start):
    return sessions.tell(Tell(name=name, text="x", start=start), DIRECTOR)


def test_a_delegation_counts_on_its_opener_s_runner(world):
    small = type(world)(cap=1)
    runner = join_with_cap(small, "jc", 1)
    tell(small, "opener", "x", Start(cwd="runtime:work/1", runner=runner))
    delegated = tell(small, "helper", "y", Start(cwd="runtime:work/1", runner=runner, owner="session:opener"))
    assert delegated.outcome == "held" and small.sessions.capacity(runner).waiting == 1  # the opener's runner is full: it waits there
    assert small.sessions.capacity().waiting == 0 and tell(small, "hub", "z", START).outcome == "started"


def test_only_its_director_sets_a_runner_s_ceilings_any_director_the_hub_s(world):
    from debussy.kernel.caller import director
    from debussy.session import SetCeilings

    runner = world.runners.join("jc", "laptop").id
    cap = SetCeilings(runner=runner, cap=2)
    assert kind_of(lambda: world.sessions.set_ceilings(cap, director("ana"))) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert kind_of(lambda: world.sessions.set_ceilings(cap, DIRECTOR)) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert kind_of(lambda: world.sessions.set_ceilings(cap, Caller("session", "x"))) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert world.sessions.ceilings(runner).cap_source == "default"
    signed = world.sessions.set_ceilings(cap, director("jc"))
    assert (signed.cap, signed.cap_source, signed.set_by, signed.set_at != "") == (2, "ledger", "jc", True)
    hub = world.sessions.set_ceilings(SetCeilings(cap=3), director("ana"))
    assert (hub.cap, hub.set_by, hub.runner) == (3, "ana", "")  # any Director sets the Hub's, signed on its row
    assert world.sessions.ceilings(runner).set_by == "jc"
    assert kind_of(lambda: world.sessions.set_ceilings(SetCeilings(runner="nope", cap=2), director("jc"))) == (Kind.NOT_FOUND, "RUNNER")


def test_the_environment_s_cap_is_the_hub_s_alone(tmp_path):
    from debussy.runners import wire as wire_runners

    ledger = open_ledger(":memory:")
    registry = wire_runners(ledger, tmp_path)
    sessions = Sessions(ledger, FakeAgent(), media=tmp_path, cap=7, cap_from_env=True, runners=registry)
    runner = registry.join("jc", "laptop").id
    assert (sessions.ceilings().cap, sessions.ceilings().cap_source) == (7, "env")
    assert (sessions.ceilings(runner).cap, sessions.ceilings(runner).cap_source) == (4, "default")


@pytest.mark.parametrize("n", [1, 10])
def test_at_rest_session_s_pass_reads_a_few_rows_and_takes_no_write_lock(world, n, tmp_path):
    for i in range(n):
        told = world.sessions.tell(Tell(name=f"s{i}", text="x", start=Start(cwd=str(tmp_path))))
        world.agent.finish(told.run)
        world.sessions.sweep()
    sent: list[str] = []
    world.ledger.db.set_trace_callback(sent.append)
    try:
        with world.ledger.metered() as took:
            swept = world.sessions.sweep()
    finally:
        world.ledger.db.set_trace_callback(None)
    # no run live, none cut, nothing waiting: three reads whatever the number of sessions, and no `BEGIN IMMEDIATE`, which held SQLite's
    # write lock against the CLI's processes on every pass (before: 5 statements, one transaction)
    assert (swept.settled, swept.delivered) == (0, 0)
    assert took.statements <= 3 and not [x for x in sent if x.startswith("BEGIN")]
