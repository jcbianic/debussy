"""A card's timeline: its journal told as time. The rule (`card.timeline`) on lines, runs and waits written out, to the second; then
`Cards.trace.timeline` through the interface, on an in-memory ledger shared with `Sessions` and `Boards`, its handler played."""

import random

import pytest

from conftest import seen_of
from debussy.card import Change, Decide, Job, NewCard
from debussy.card.timeline import Run, Split, ended_at, stay, timeline
from debussy.journal import Entry
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import instant
from debussy.session import Start, Tell

HANDLER = Caller("session", "id-0001")  # the first session of the world: the handler of the first card


def at(hm: str) -> str:
    return f"2026-11-09T{hm}:00Z"


def line(n, hm, kind, text="", by=DIRECTOR, **data):
    return Entry(owner="card:1", at=at(hm), actor=by, kind=kind, text=text, id=n, data=data)


# A card framed then built: the Director takes 30 minutes to decide on its framing, its handler runs before and after.
FRAMED = [
    line(1, "10:00", "created", "Un tableau"),
    line(2, "10:00", "state", "framing"),
    line(3, "10:10", "artifact", "cadrage.md", HANDLER, type="framing", file="1-cadrage.md"),
    line(4, "10:40", "decision", "Verdict de cadrage : Go", decision="framing", option="go", note="", green="1"),
    line(5, "10:41", "state", "build", HANDLER),
    line(6, "10:50", "question", "Quel tri ?", HANDLER),
]
AWAITED = [(), (), ("Verdict de cadrage",), (), (), ()]  # after each line: the decisions only the Director takes, then awaited
RUNS = [
    Run("id-1", "card-1", 1, "done", at("10:00"), at("10:12"), cost=1.2),
    Run("id-1", "card-1", 2, "running", at("10:45"), None, cost=0.5),
]


def test_a_phase_per_state_its_time_in_three_parts_that_add_up():
    t = timeline(FRAMED, RUNS, AWAITED, end=at("11:00"), live=True)
    assert (t.start, t.end, t.live) == (at("10:00"), at("11:00"), True)
    assert t.split == Split(work=1500, wait=1800, system=300)  # the run's 2 minutes inside the wait are the wait's
    framing, build = t.phases
    assert (framing.state, framing.start, framing.end, framing.open, framing.moved) == (
        "framing",
        at("10:00"),
        at("10:41"),
        False,
        FRAMED[1],
    )
    assert framing.split == Split(work=600, wait=1800, system=60)
    assert (build.state, build.start, build.end, build.open, build.moved) == ("build", at("10:41"), at("11:00"), True, FRAMED[4])
    assert build.split == Split(work=900, wait=0, system=240)
    assert (framing.cost, build.cost, t.cost) == (1.2, 0.5, 1.7)


def test_a_phases_rows_are_its_lines_its_runs_and_its_waits_in_time():
    framing, build = timeline(FRAMED, RUNS, AWAITED, end=at("11:00"), live=True).phases
    what = [(r.at[11:16], r.entry.kind if r.entry else "run" if r.run else "wait", r.seconds, r.friction) for r in framing.rows]
    assert what == [
        ("10:00", "created", 0, False),
        ("10:00", "run", 720, False),
        ("10:10", "artifact", 0, False),
        ("10:10", "wait", 1800, True),  # over 20 minutes: friction
        ("10:40", "decision", 0, False),
    ]
    wait = framing.rows[3].wait
    assert wait is not None and (wait.decisions, wait.open, wait.end) == (("Verdict de cadrage",), False, at("10:40"))
    assert [(r.at[11:16], r.run.n if r.run else r.entry.kind if r.entry else "") for r in build.rows] == [
        ("10:45", 2),
        ("10:50", "question"),
    ]
    assert build.rows[0].seconds == 900


def test_friction_is_counted_and_an_open_wait_says_how_long_the_director_has_been_awaited():
    entries = [*FRAMED[:3], line(4, "10:20", "decision", "Validation : Corriger", decision="validation", option="fix", note="n", green="")]
    runs = [Run("id-2", "sub", 1, "failed", at("10:05"), at("10:06")), Run("id-3", "sub2", 1, "lost", at("10:07"), at("10:08"))]
    t = timeline(entries, runs, [(), (), ("Verdict de cadrage",), ("Verdict de cadrage",)], end=at("10:45"), live=True)
    assert t.friction == {"failed": 2, "long_wait": 1, "not_green": 1}
    assert (t.runs, t.sessions, t.interventions) == (2, 2, 1)  # the Director's one line (the decision) but those of its life
    assert t.waiting == 2100 and t.split.wait == 2100
    [phase] = t.phases
    wait = next(r.wait for r in phase.rows if r.wait)
    assert wait.open and wait.end == at("10:45") and phase.open
    assert next(r for r in phase.rows if r.entry and r.entry.kind == "decision").friction


def test_an_archived_card_ends_when_it_was_archived_and_nothing_is_open():
    t = timeline(FRAMED[:3], RUNS[:1], AWAITED[:3], end=at("10:20"), live=False)
    assert (t.end, t.live, t.waiting) == (at("10:20"), False, 0)
    [phase] = t.phases
    assert not phase.open and phase.split == Split(work=600, wait=600, system=0)
    assert not next(r.wait for r in phase.rows if r.wait).open
    assert t.friction == {}


def test_a_card_on_no_state_is_one_phase_and_lines_before_its_first_state_are_a_phase_when_they_last():
    [loose] = timeline([line(1, "10:00", "created", "Libre")], [], [()], end=at("10:30"), live=True).phases
    assert (loose.state, loose.moved, loose.split) == ("", None, Split(system=1800))
    late = [line(1, "10:00", "created", "Libre"), line(2, "10:05", "state", "todo")]
    before, todo = timeline(late, [], [(), ()], end=at("10:30"), live=True).phases
    assert (before.state, before.end, [r.entry.kind for r in before.rows if r.entry]) == ("", at("10:05"), ["created"])
    assert (todo.state, todo.rows) == ("todo", ())


def test_a_runs_cost_is_spread_over_the_phases_by_its_time_in_each():
    entries = [line(1, "10:00", "created"), line(2, "10:00", "state", "a"), line(3, "10:40", "state", "b")]
    runs = [
        Run("id-1", "card-1", 1, "done", at("10:30"), at("10:50"), cost=2.0),
        Run("id-1", "card-1", 2, "done", at("10:55"), at("10:55"), 0.3),
    ]
    a, b = timeline(entries, runs, [(), (), ()], end=at("11:00"), live=True).phases
    assert (a.cost, b.cost) == (1.0, 1.3)  # a run that lasted no time costs wholly where it began
    assert [r.seconds for r in b.rows] == [0]  # the run that started in `a` is a row of `a`


AUTO = """
[board]
name = "Auto"

[[types]]
id = "work"
handler = "card-handler"
[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser", note = true }]

[[states]]
id = "framing"
label = "Cadrage"

[[states]]
id = "build"
label = "Construction"
when = { decision = "framing" }

[[types.journal]]
id = "question"
label = "Question au Directeur"

"""


def test_a_cards_timeline_reads_its_journal_its_sessions_runs_and_the_directors_waits(world, tmp_path):
    world.define("auto", AUTO)
    c = str(world.cards.create(NewCard(title="Un tableau", board="auto")).id)
    run = world.sessions.get("card-1").runs[0].id
    sub = world.sessions.tell(Tell(name="sub", text="Lis le code.", start=Start(owner="session:card-1")), DIRECTOR)
    f = tmp_path / "cadrage.md"
    f.write_text("le cadrage")
    world.cards.deposits.deposit(c, "framing", [f], HANDLER)
    world.agent.finish(run, cost=0.4)
    world.agent.finish(sub.run, cost=0.1, rc=1, error=True)
    world.sessions.sweep()
    world.cards.write(c, Decide(seen=seen_of(world.cards, c), decision="framing", option="go"))
    world.cards.set(c, Change.to_state("build"), HANDLER)
    t = world.cards.trace.timeline(c)
    assert (t.card, t.live, t.cost_usd) == (1, True, 0.5)
    assert t.total_s == t.split.work_s + t.split.wait_s + t.split.system_s > 0
    framing, build = t.phases
    assert (framing.state, framing.label, framing.by_name, build.label, build.by_name, build.open) == (
        "framing", "Cadrage", "director", "Construction", "card-handler · Un tableau", True,
    )  # fmt: skip
    kinds = [(r.kind, r.session_name or r.text) for r in framing.rows]
    assert ("run", "card-handler · Un tableau") in kinds and ("run", "sub") in kinds and ("wait", "Verdict de cadrage") in kinds
    assert [(r.status, r.open) for r in framing.rows if r.kind == "run"] == [("done", False), ("failed", False), ("starting", True)]
    assert next(r for r in framing.rows if r.kind == "artifact").actor_name == "card-handler · Un tableau"
    assert [(f.kind, f.count) for f in t.friction] == [("failed", 1)]
    assert (t.runs, t.sessions, t.interventions) == (3, 2, 1)
    assert sum(p.total_s for p in t.phases) == t.total_s


def test_a_card_on_no_board_has_no_wait_and_an_archived_one_ends_when_it_was_archived(world):
    c = str(world.cards.create(NewCard(title="Libre", state="todo")).id)
    world.cards.set(c, Change.archived(reason="fini"))
    t = world.cards.trace.timeline(c)
    assert (t.live, t.end, t.split.wait_s, [p.label for p in t.phases]) == (False, world.cards.get(c).card.archived_at, 0, ["todo"])
    assert [r.kind for r in t.phases[0].rows] == ["created", "archived"]


def test_a_board_that_no_longer_reads_leaves_the_timeline_its_words_and_no_wait(world):
    world.define("auto", AUTO)
    c = str(world.cards.create(NewCard(title="Un tableau", board="auto")).id)
    world.outdate("auto", AUTO.replace('[[types]]\nid = "work"', '[[types]]\nid = "work"\nfuture = true', 1))
    t = world.cards.trace.timeline(c)
    assert ([p.label for p in t.phases], t.split.wait_s) == (["framing"], 0)


def test_aside_time_is_the_directors_wait_and_nothing_else_moves():
    journal = [
        *FRAMED[:2],
        line(3, "10:10", "paused", "le temps de réfléchir"),
        line(4, "10:40", "resumed"),
        line(5, "10:50", "resumed"),
    ]
    t = timeline(journal, [], [()] * 5, end=at("11:00"), live=True)
    assert t.split == Split(work=0, wait=1800, system=1800) and t.waiting == 0
    assert t.friction == {}  # an aside stretch is a choice, not a long wait to blame


def test_a_card_still_put_aside_counts_to_now_and_a_run_inside_it_stays_the_waits():
    journal = [*FRAMED[:2], line(3, "10:10", "paused")]
    runs = [Run("id-1", "card-1", 1, "done", at("10:00"), at("10:20"))]
    t = timeline(journal, runs, [()] * 3, end=at("11:00"), live=True)
    assert t.split == Split(work=600, wait=3000, system=0)  # its run finishes inside the pause: that part is still the wait's


def job(id, asked, started="", ended="", ending="", code=None, owner="id-1", detached=False):
    """A job of a card's session, its three stamps as hours and minutes (seconds allowed as `10:20:30`)."""

    def stamp_of(hm):
        return "" if not hm else f"2026-11-09T{hm if hm.count(':') == 2 else hm + ':00'}Z"

    return Job(id, owner, f"pytest -k {id}", stamp_of(asked), stamp_of(started), 0, stamp_of(ended), ending, code, detached)


def jobs_of(phase):
    return [r for r in phase.rows if r.job]


def test_a_job_is_a_row_of_the_phase_it_was_asked_in_with_its_wait_its_run_and_its_ending():
    failed = job(12, "10:20", "10:25", "10:30", "failed", 1)
    framing, build = timeline(FRAMED, RUNS, AWAITED, jobs=[failed], end=at("11:00"), live=True).phases
    assert jobs_of(build) == []
    (row,) = jobs_of(framing)
    assert (row.at, row.job, row.queued, row.seconds, row.friction, row.long_queue) == (at("10:20"), failed, 300, 300, True, False)
    done = job(13, "10:42", "10:42:30", "10:50", "ok", 0)
    (row,) = jobs_of(timeline(FRAMED, RUNS, AWAITED, jobs=[done], end=at("11:00"), live=True).phases[1])
    assert (row.queued, row.seconds, row.friction) == (30, 450, False)
    cancelled = job(14, "10:45", "", "10:48", "cancelled")
    (row,) = jobs_of(timeline(FRAMED, RUNS, AWAITED, jobs=[cancelled], end=at("11:00"), live=True).phases[1])
    assert (row.queued, row.seconds, row.friction) == (180, 0, False)


def test_a_job_asked_in_one_phase_and_run_in_the_next_stays_in_the_first():
    straddling = job(15, "10:38", "10:45", "10:55", "ok", 0)  # the build state began at 10:41
    framing, build = timeline(FRAMED, RUNS, AWAITED, jobs=[straddling], end=at("11:00"), live=True).phases
    assert [r.job.id for r in jobs_of(framing)] == [15] and jobs_of(build) == []
    assert (jobs_of(framing)[0].queued, jobs_of(framing)[0].seconds) == (420, 600)


def test_a_failed_expired_memory_or_lost_job_is_friction_and_a_cancelled_one_is_not():
    ends = {"failed": 1, "expired": None, "memory": -9, "lost": None, "ok": 0, "cancelled": None}
    jobs = [job(n, "10:20", "10:21", "10:22", ending, code) for n, (ending, code) in enumerate(ends.items(), 1)]
    t = timeline(FRAMED, RUNS, AWAITED, jobs=jobs, end=at("11:00"), live=True)
    assert {r.job.ending: r.friction for r in jobs_of(t.phases[0])} == {
        "failed": True,
        "expired": True,
        "memory": True,
        "lost": True,
        "ok": False,
        "cancelled": False,
    }
    assert t.friction["job_failed"] == 4


def test_over_twenty_minutes_in_line_is_a_long_queue():
    just_under = job(1, "10:00", "10:19:59", "10:25", "ok", 0)
    just_over = job(2, "10:00", "10:20:01", "10:25", "ok", 0)
    t = timeline(FRAMED, RUNS, AWAITED, jobs=[just_under, just_over], end=at("11:00"), live=True)
    assert {r.job.id: r.long_queue for r in jobs_of(t.phases[0])} == {1: False, 2: True}
    assert t.friction["long_queue"] == 1
    assert not any(r.friction for r in jobs_of(t.phases[0]))  # a long queue is its own flag: the row's friction is the job's failure


def test_a_live_job_lasts_to_the_end_of_the_timeline():
    running = job(1, "10:44", "10:50")
    queued = job(2, "10:45")
    t = timeline(FRAMED, RUNS, AWAITED, jobs=[running, queued], end=at("11:00"), live=True)
    by = {r.job.id: r for r in jobs_of(t.phases[1])}
    assert (by[1].queued, by[1].seconds) == (360, 600)
    assert (by[2].queued, by[2].seconds) == (900, 0)
    assert by[2].long_queue is False
    assert not by[1].friction and not by[2].friction


BUILD = [line(1, "10:00", "created", "Un tableau"), line(2, "10:00", "state", "build")]


def five(t):
    """A split as (work, job_run, job_queued, wait, system), in minutes."""
    x = t.split if hasattr(t, "split") else t
    return tuple(v // 60 for v in (x.work, x.job_run, x.job_queued, x.wait, x.system))


def run(session, start, end=None):
    return Run(session, f"card-{session}", 1, "running" if end is None else "done", at(start), at(end) if end else None)


def test_the_five_parts_add_up_to_the_whole_and_to_each_phase():
    scenarios: list[tuple[list[Entry], list[Run], list[tuple[str, ...]], list[Job]]] = [
        (FRAMED, RUNS, AWAITED, [job(1, "10:00", "10:20", "10:50", "failed", 1), job(2, "10:30", "", "10:35", "cancelled")]),
        (FRAMED, RUNS, AWAITED, [job(1, "10:05", "10:30", "", detached=True), job(2, "10:44", "10:46", "10:52", "ok", 0)]),
        (FRAMED, RUNS, AWAITED, [job(1, "10:00", "10:15", "10:55", "ok", 0, owner="id-9"), job(2, "10:00", "10:41", "", detached=True)]),
        (BUILD, [run("id-1", "10:00"), run("id-2", "10:10", "10:30")], [(), ()], [job(1, "10:05", "10:20", "10:50", "ok", 0)]),
        (BUILD, [], [(), ()], [job(1, "10:00", "10:40", "", detached=True), job(2, "10:20", "10:30", "10:35", "ok", 0, detached=True)]),
    ]
    for journal, runs, awaited, jobs in scenarios:
        t = timeline(journal, runs, awaited, jobs=jobs, end=at("11:00"), live=True)
        assert t.split.total == 3600
        assert [p.split.total for p in t.phases] == [(_s(p.end) - _s(p.start)) for p in t.phases]
        assert sum(p.split.total for p in t.phases) == t.split.total
        assert all(v >= 0 for v in (t.split.work, t.split.job_run, t.split.job_queued, t.split.wait, t.split.system))


def _s(x):
    return int(instant(x).timestamp())


def test_a_handler_blocked_on_its_foreground_job_is_job_time_not_work():
    t = timeline(BUILD, [run("id-1", "10:00")], [(), ()], jobs=[job(1, "10:10", "10:25", "10:40", "ok", 0)], end=at("11:00"), live=True)
    assert five(t) == (30, 15, 15, 0, 0)  # 10 min of work, 15 in line, 15 running, 20 of work again: the handler's run never stopped


def test_a_delegation_working_during_a_detached_job_is_still_work():
    runs = [run("id-1", "10:00", "10:10"), run("id-2", "10:00")]
    t = timeline(BUILD, runs, [(), ()], jobs=[job(1, "10:20", "10:25", "10:50", "ok", 0, detached=True)], end=at("11:00"), live=True)
    assert five(t) == (60, 0, 0, 0, 0)


def test_a_foreground_job_blocks_only_the_session_that_asked_it():
    runs = [run("id-1", "10:00"), run("id-2", "10:10", "10:30")]  # the delegation works while the handler waits on its job
    t = timeline(BUILD, runs, [(), ()], jobs=[job(1, "10:00", "10:00", "10:30", "ok", 0)], end=at("11:00"), live=True)
    assert five(t) == (50, 10, 0, 0, 0)


def test_the_director_s_wait_comes_first():
    journal = [*BUILD, line(3, "10:10", "paused"), line(4, "10:40", "resumed")]
    jobs = [job(1, "10:00", "10:20", "10:50", "ok", 0)]
    t = timeline(journal, [run("id-1", "10:00")], [()] * 4, jobs=jobs, end=at("11:00"), live=True)
    assert five(t) == (
        10,
        10,
        10,
        30,
        0,
    )  # the pause first; then 10:00-10:10 in line, 10:40-10:50 running, and work only once the job ended


def test_a_detached_job_while_nothing_runs_is_job_time():
    jobs = [job(1, "10:10", "10:20", "10:40", "ok", 0, detached=True), job(2, "10:15", "", "", detached=True)]
    t = timeline(BUILD, [], [(), ()], jobs=jobs, end=at("11:00"), live=True)
    assert five(t) == (0, 20, 30, 0, 10)  # the second waits in line, to now, while the first does not run; before 10:10, nothing


def test_a_card_waiting_for_a_place_on_its_board_stays_system():
    t = timeline(BUILD, [run("id-1", "10:00", "10:10")], [(), ()], end=at("11:00"), live=True)
    assert five(t) == (10, 0, 0, 0, 50)  # nothing runs, no job waits: the board's capacity is `system`, never `job_queued`


ENDS = """
[board]
name = "Fins"

[[types]]
id = "work"

[[states]]
id = "build"
label = "Construction"

[[states]]
id = "done"
end = "success"

[[states]]
id = "published"
end = "success"
from = ["done"]

[[states]]
id = "dropped"
end = "failure"
"""


def _started(world, when="2026-11-20T10:00:00Z"):
    world.define("ends", ENDS)
    world.at = when
    return str(world.cards.create(NewCard(title="Une carte", board="ends")).id)


def test_the_total_of_a_succeeded_card_stops_at_its_success_when_it_is_left_in_place(world):
    c = _started(world)
    world.at = "2026-11-20T10:40:00Z"
    world.cards.set(c, Change.to_state("done"))
    world.at = "2026-11-20T14:20:00Z"
    t = world.cards.trace.timeline(c)
    state_at = world.cards.get(c).card.state_at
    assert t.lead is not None and t.lead.total_s == 2400 == (instant(state_at) - instant("2026-11-20T10:00:00Z")).seconds
    assert t.total_s == t.lead.total_s
    assert t.after_s == 13200


@pytest.mark.proves("513:C1")
def test_a_delivered_card_lasts_the_same_tomorrow(world):
    c = _started(world)
    world.at = "2026-11-20T10:40:00Z"
    world.cards.set(c, Change.to_state("done"))
    world.at = "2026-11-20T12:00:00Z"
    today = world.cards.trace.timeline(c).total_s
    world.at = "2026-11-21T12:00:00Z"
    assert world.cards.trace.timeline(c).total_s == today == 2400
    world.at = "2026-11-22T12:00:00Z"
    world.cards.set(c, Change.archived(reason="fini"))
    assert world.cards.trace.timeline(c).total_s == today


@pytest.mark.proves("513:C2")
def test_the_total_stops_at_the_entry_into_a_failure_end_too(world):
    c = _started(world)
    world.at = "2026-11-20T10:20:00Z"
    world.cards.set(c, Change.to_state("dropped"))
    world.at = "2026-11-20T12:00:00Z"
    t = world.cards.trace.timeline(c)
    assert (t.total_s, t.after_s) == (1200, 6000)
    d = _started(world, "2026-11-21T10:00:00Z")
    world.at = "2026-11-21T10:30:00Z"
    world.cards.set(d, Change.to_state("done"))
    world.at = "2026-11-21T11:00:00Z"
    world.cards.set(d, Change.to_state("published"))
    world.at = "2026-11-21T12:00:00Z"
    t = world.cards.trace.timeline(d)
    assert (t.total_s, t.after_s) == (1800, 5400)  # stops at `done`, not at `published`


@pytest.mark.proves("513:C3")
def test_the_time_after_the_end_is_after_s_and_its_phases_say_so(world):
    c = _started(world)
    world.at = "2026-11-20T10:40:00Z"
    world.cards.set(c, Change.to_state("done"))
    world.at = "2026-11-20T11:00:00Z"
    t = world.cards.trace.timeline(c)
    assert [p.after for p in t.phases] == [False, True]
    assert t.after_s == sum(p.total_s for p in t.phases if p.after) == 1200
    assert t.total_s + t.after_s == (instant(t.end) - instant(t.start)).seconds


@pytest.mark.proves("513:C5")
def test_a_card_under_way_keeps_its_whole_time(world):
    c = _started(world)
    world.at = "2026-11-20T10:25:00Z"
    t = world.cards.trace.timeline(c)
    assert (t.total_s, t.after_s) == (1500, 0)
    assert not any(p.after for p in t.phases)


def test_the_lead_of_a_card_under_way_is_its_whole_time_at_that_instant(world):
    c = _started(world)
    world.at = "2026-11-20T10:25:00Z"
    t = world.cards.trace.timeline(c)
    assert t.lead is not None and t.lead.total_s == t.total_s == 1500
    assert (t.lead.work_s, t.lead.wait_s, t.lead.system_s) == (t.split.work_s, t.split.wait_s, t.split.system_s)
    assert t.lead.jobs_s == t.split.job_run_s + t.split.job_queued_s  # the jobs' part is the brick's: no screen adds it up
    assert t.lead.total_s == t.lead.work_s + t.lead.jobs_s + t.lead.wait_s + t.lead.system_s


def test_a_card_that_failed_has_no_lead(world):
    c = _started(world)
    world.at = "2026-11-20T10:20:00Z"
    world.cards.set(c, Change.to_state("dropped"))
    world.at = "2026-11-20T12:00:00Z"
    t = world.cards.trace.timeline(c)
    assert t.lead is None and t.lead_why == "failed"  # the brick says why the delay is absent


def test_a_cards_lead_parts_add_up_to_its_lead(world):
    c = _started(world)
    world.at = "2026-11-20T10:40:00Z"
    world.cards.set(c, Change.to_state("done"))
    world.at = "2026-11-20T11:00:00Z"
    t = world.cards.trace.timeline(c)
    assert t.lead is not None
    assert sum(getattr(t.lead, k) for k in ("work_s", "job_run_s", "job_queued_s", "wait_s", "system_s")) == t.lead.total_s


def test_the_rule_cuts_the_lead_where_the_card_entered_the_end_it_rests_in():
    ended = {"done": "success", "shipped": "success", "dropped": "failure"}
    outcome = lambda state: ended.get(state, "")  # noqa: E731
    journal = [*FRAMED[:5], line(7, "10:42", "state", "done"), line(8, "10:55", "state", "shipped")]
    awaited = [*AWAITED[:5], (), ()]
    t = timeline(journal, RUNS, awaited, end=at("11:00"), live=True, outcome=outcome)
    assert t.lead is not None and t.lead.total == 2520 and t.lead.wait == 1800  # 10:00 to 10:42, the entry into `done`
    assert t.split.total == 2520 and t.after == 1080  # the total stops there too; the rest is told apart
    failed = [*FRAMED[:5], line(7, "10:42", "state", "dropped")]
    assert timeline(failed, RUNS, [*AWAITED[:5], ()], end=at("11:00"), live=True, outcome=outcome).lead is None


def _ends(*states):
    return [line(i, f"10:{i:02d}", "state", s) for i, s in enumerate(states, 1)]


OUTCOME = {"done": "success", "published": "success", "dropped": "failure"}.get


def clock(minute: int) -> str:
    return f"{9 + minute // 60:02d}:{minute % 60:02d}"


def test_a_stay_read_once_is_at_any_instant_the_net_time_of_the_phase_left_open():
    """The stay is read from the journal once, then told at each read (`stay`, `Stay.net`): at every instant after the last line it says
    what a timeline drawn then says of its open phase, whatever waits and pauses came before, or run on."""
    rnd = random.Random(7)
    seen = set()
    for _ in range(300):
        lines, minute = [line(1, "09:00", "created", "Un tableau")], 0
        awaited: list[tuple[str, ...]] = [()]
        for n in range(2, rnd.randint(3, 12)):
            minute += rnd.choice((0, 3, 25))
            kind = rnd.choice(("state", "paused", "resumed", "artifact", "decision", "progress"))
            lines.append(line(n, clock(minute), kind, "build", type="framing", decision="framing"))
            awaited.append(rnd.choice(((), ("Verdict de cadrage",))))
        once = stay(lines, awaited)
        for later in (0, 1, 40, 300):
            now = at(clock(minute + later))
            [phase] = [p for p in timeline(lines, (), awaited, end=now, live=True).phases if p.open]
            assert once.net(now) == phase.split.net, (lines, awaited, now)
            seen.add((phase.split.wait > 0, phase.split.net > 0))
    assert seen == {(False, False), (False, True), (True, False), (True, True)}


def test_ended_at_is_empty_for_a_card_that_is_not_at_an_end():
    assert ended_at(_ends("build", "review"), lambda s: OUTCOME(s, "")) == ""


def test_ended_at_is_the_entry_into_the_first_of_chained_ends():
    entries = _ends("build", "done", "published")
    assert ended_at(entries, lambda s: OUTCOME(s, "")) == entries[1].at


def test_ended_at_of_a_reopened_card_is_its_second_entry_into_the_end():
    entries = _ends("done", "review", "done")
    assert ended_at(entries, lambda s: OUTCOME(s, "")) == entries[2].at


def test_ended_at_of_a_failure_is_its_instant():
    entries = _ends("build", "dropped")
    assert ended_at(entries, lambda s: OUTCOME(s, "")) == entries[1].at
