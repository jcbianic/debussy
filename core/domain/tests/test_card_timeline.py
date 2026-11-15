"""A card's timeline: its journal told as time. The rule (`card.timeline`) on lines, runs and waits written out, to the second; then
`Cards.timeline` through the interface, on an in-memory ledger shared with `Sessions` and `Boards`, its orchestrator played."""

from debussy.card import Decide, NewCard
from debussy.card.timeline import Run, Split, timeline
from debussy.journal import Entry
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.session import Start, Tell

ORCHESTRATOR = Caller("session", "id-0001")  # the first session of the world: the orchestrator of the first card


def at(hm: str) -> str:
    return f"2026-11-09T{hm}:00Z"


def line(n, hm, kind, text="", by=DIRECTOR, **data):
    return Entry(owner="card:1", at=at(hm), actor=by, kind=kind, text=text, id=n, data=data)


# A card framed then built: the Director takes 30 minutes to decide on its framing, its orchestrator runs before and after.
FRAMED = [
    line(1, "10:00", "created", "Un tableau"),
    line(2, "10:00", "state", "framing"),
    line(3, "10:10", "artifact", "cadrage.md", ORCHESTRATOR, type="framing", file="1-cadrage.md"),
    line(4, "10:40", "decision", "Verdict de cadrage : Go", decision="framing", option="go", note="", green="1"),
    line(5, "10:41", "state", "build", ORCHESTRATOR),
    line(6, "10:50", "question", "Quel tri ?", ORCHESTRATOR),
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
    assert build.rows[0].seconds == 900  # a run still going runs to the end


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
    assert next(r for r in phase.rows if r.entry and r.entry.kind == "decision").friction  # not green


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


# ---- through the interface


AUTO = """
[board]
name = "Auto"

[[types]]
id = "work"
orchestrator = "card-orchestrator"
[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
by = "director"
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

[agents.card-orchestrator]
instructions = "Fais avancer la carte."
"""


def test_a_cards_timeline_reads_its_journal_its_sessions_runs_and_the_directors_waits(world, tmp_path):
    world.define("auto", AUTO)
    c = str(world.cards.create(NewCard(title="Un tableau", board="auto")).id)
    run = world.sessions.get("card-1").runs[0].id
    sub = world.sessions.tell(Tell(name="sub", text="Lis le code.", start=Start()), ORCHESTRATOR)  # owned by the orchestrator
    f = tmp_path / "cadrage.md"
    f.write_text("le cadrage")
    world.cards.deposit(c, "framing", f, ORCHESTRATOR)
    world.agent.finish(run, cost=0.4)
    world.agent.finish(sub.run, cost=0.1, rc=1, error=True)
    world.sessions.sweep()
    world.cards.decide(c, Decide(decision="framing", option="go"))
    world.cards.set_state(c, "build", ORCHESTRATOR)
    t = world.cards.timeline(c)
    assert (t.card, t.live, t.cost_usd) == (1, True, 0.5)
    assert t.total_s == t.split.work_s + t.split.wait_s + t.split.system_s > 0
    framing, build = t.phases
    assert (framing.state, framing.label, framing.by_name, build.label, build.by_name, build.open) == (
        "framing", "Cadrage", "director", "Construction", "card-1", True,
    )  # fmt: skip
    kinds = [(r.kind, r.session_name or r.text) for r in framing.rows]
    assert ("run", "card-1") in kinds and ("run", "sub") in kinds and ("wait", "Verdict de cadrage") in kinds  # its sub-session's too
    assert [(r.status, r.open) for r in framing.rows if r.kind == "run"] == [("done", False), ("failed", False), ("starting", True)]  # the
    # decision, told to the orchestrator, woke it
    assert next(r for r in framing.rows if r.kind == "artifact").actor_name == "card-1"
    assert [(f.kind, f.count) for f in t.friction] == [("failed", 1)]
    assert (t.runs, t.sessions, t.interventions) == (3, 2, 1)
    assert sum(p.total_s for p in t.phases) == t.total_s


def test_a_card_on_no_board_has_no_wait_and_an_archived_one_ends_when_it_was_archived(world):
    c = str(world.cards.create(NewCard(title="Libre", state="todo")).id)
    world.cards.archive(c, reason="fini")
    t = world.cards.timeline(c)
    assert (t.live, t.end, t.split.wait_s, [p.label for p in t.phases]) == (False, world.cards.get(c).card.archived_at, 0, ["todo"])
    assert [r.kind for r in t.phases[0].rows] == ["created", "archived"]


def test_a_board_that_no_longer_reads_leaves_the_timeline_its_words_and_no_wait(world):
    world.define("auto", AUTO)
    c = str(world.cards.create(NewCard(title="Un tableau", board="auto")).id)
    world.outdate("auto", AUTO.replace('[[types]]\nid = "work"', '[[types]]\nid = "work"\nfuture = true', 1))
    t = world.cards.timeline(c)
    assert ([p.label for p in t.phases], t.split.wait_s) == (["framing"], 0)


def test_aside_time_is_the_directors_wait_and_nothing_else_moves():
    journal = [
        *FRAMED[:2],
        line(3, "10:10", "paused", "le temps de réfléchir"),
        line(4, "10:40", "resumed"),
        line(5, "10:50", "resumed"),  # a resumption nothing paused changes nothing
    ]
    t = timeline(journal, [], [()] * 5, end=at("11:00"), live=True)
    assert t.split == Split(work=0, wait=1800, system=1800) and t.waiting == 0  # the Director is not awaited for a verdict
    assert t.friction == {}  # an aside stretch is a choice, not a long wait to blame


def test_a_card_still_put_aside_counts_to_now_and_a_run_inside_it_stays_the_waits():
    journal = [*FRAMED[:2], line(3, "10:10", "paused")]
    runs = [Run("id-1", "card-1", 1, "done", at("10:00"), at("10:20"))]
    t = timeline(journal, runs, [()] * 3, end=at("11:00"), live=True)
    assert t.split == Split(work=600, wait=3000, system=0)  # its run finishes inside the pause: that part is still the wait's
