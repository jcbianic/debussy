"""The budget of the Session brick: dollars over a sliding period that the BUDGET barrier lets the runs cost, a soft barrier after PAUSE and
CAPACITY, set by the Director with no restart (ADR 0049, D5). Through `Sessions`, on a FakeAgent and an in-memory ledger."""

import sqlite3

import pytest

from debussy import session
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger
from debussy.session import FakeAgent, SetCeilings, Start, Tell
from debussy.session import Sessions as Brick

START = Start(cwd="/w", model="sonnet")
T0 = "2026-11-08T10:00:00Z"
T1 = "2026-11-08T10:30:00Z"
NEXT_DAY = "2026-11-09T10:31:00Z"


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def tell(w, name, text="x"):
    return w.sessions.tell(Tell(name=name, text=text, start=START))


def set_(w, **kw):
    return w.sessions.set_ceilings(SetCeilings(**kw), DIRECTOR)


def spend(w, name, cost):
    """A session starts, its run ends at `cost`, and the pass settles it."""
    t = tell(w, name)
    w.agent.finish(t.run, cost=cost)
    w.sessions.sweep()


def test_under_the_budget_a_run_starts(world):
    world.at = T0
    spend(world, "a", 9.99)
    set_(world, budget_usd=10)
    assert tell(world, "b").outcome == "started"
    assert world.sessions.capacity().budget_held is False


def test_a_reached_budget_holds_the_message(world):
    world.at = T0
    spend(world, "a", 10.0)
    set_(world, budget_usd=10, period="day")
    held = tell(world, "b")
    assert (held.outcome, world.sessions.get("b").session.status) == ("held", "held")
    assert "budget atteint" in held.why  # the barrier's `why`: the trail keeps no barrier code for a held start
    c = world.sessions.capacity()
    assert (c.budget_usd, c.period, c.spent, c.budget_held) == (10, "day", 10.0, True)


def test_a_budget_is_kept_to_the_cent(world):
    set_(world, budget_usd=10.004)
    assert world.sessions.ceilings().budget_usd == 10.0
    assert kind_of(lambda: set_(world, budget_usd=0.004)) == (Kind.INVALID, "BUDGET")  # a cent is the least, after rounding


def test_the_why_of_a_held_budget_says_the_amount_the_ceiling_and_the_period(world):
    world.at = T0
    spend(world, "a", 12.4)
    set_(world, budget_usd=10, period="day")
    assert tell(world, "b").why == "budget atteint : 12,40 $ dépensés sur 24 h pour 10 $ : en attente"
    set_(world, budget_usd=12.5, period="week")
    spend(world, "c", 0.1)  # 12,50 over 7 d: reached
    assert tell(world, "d").why == "budget atteint : 12,50 $ dépensés sur 7 j pour 12,50 $ : en attente"


def test_pause_comes_before_the_budget(world):
    world.at = T0
    spend(world, "a", 10.0)
    set_(world, budget_usd=10)
    world.paused = True
    assert kind_of(lambda: tell(world, "b")) == (Kind.REFUSED, "PAUSE")


def test_the_capacity_comes_before_the_budget(world):
    small = type(world)(cap=1)
    small.at = T0
    spend(small, "a", 10.0)
    tell(small, "run")  # the only place is taken
    set_(small, budget_usd=10)
    assert "sessions en cours" in tell(small, "b").why  # the capacity objects first


@pytest.mark.parametrize("lift", ["raise", "lift", "window"])
def test_the_sweep_delivers_when_the_budget_is_raised_lifted_or_the_window_empties(world, lift):
    world.at = T0
    spend(world, "a", 10.0)
    set_(world, budget_usd=10)
    assert tell(world, "b").outcome == "held"
    world.sessions.sweep()
    assert world.sessions.get("b").session.status == "held"  # still held: the barrier is shut
    if lift == "raise":
        set_(world, budget_usd=10.01)
    elif lift == "lift":
        set_(world, no_budget=True)
    else:
        world.at = NEXT_DAY
    world.sessions.sweep()
    assert world.sessions.get("b").session.status == "starting"


def test_a_running_run_is_not_stopped_by_the_budget(world):
    world.at = T0
    t = tell(world, "a")
    set_(world, budget_usd=0.01)
    spend(world, "done", 5.0)
    assert world.sessions.get("a").session.status in ("starting", "running")
    world.agent.finish(t.run, cost=1.0)
    world.sessions.sweep()
    assert world.sessions.get("a").session.status == "done"  # it ran to its end


def test_spent_sums_every_sessions_runs_and_ignores_a_run_without_cost(world):
    world.at = T0
    spend(world, "root", 1.0)
    sub = world.sessions.tell(Tell(name="sub", text="x", start=Start(cwd="/w", owner="session:root")))
    world.agent.finish(sub.run, cost=0.25)
    world.sessions.sweep()
    spend(world, "archived", 0.5)
    world.sessions.archive("archived")
    tell(world, "nocost")  # its run has not said its cost: it counts for nothing
    set_(world, budget_usd=100)
    assert world.sessions.ceilings().spent == 1.75


def test_a_run_counts_from_its_start_not_from_its_end(world):
    world.at = T0
    t = tell(world, "long")
    set_(world, budget_usd=100)
    world.at = NEXT_DAY  # a day later, its run ends: it started more than 24 h ago
    world.agent.finish(t.run, cost=3.0)
    world.sessions.sweep()
    assert world.sessions.ceilings().spent == 0.0


def test_the_pass_sums_the_runs_once(world):
    world.at = T0
    spend(world, "a", 10.0)
    set_(world, budget_usd=10)
    for name in "bcd":
        tell(world, name)  # three messages wait
    sums = []
    world.ledger.db.set_trace_callback(lambda q: sums.append(q) if "SUM(r.cost_usd)" in q else None)
    world.sessions.sweep()
    world.ledger.db.set_trace_callback(None)
    assert len(sums) == 1


def test_no_budget_means_no_gate(world):
    world.at = T0
    spend(world, "a", 1000.0)
    c = world.sessions.capacity()
    assert (c.budget_usd, c.spent, c.budget_held) == (None, 0.0, False)
    assert tell(world, "b").outcome == "started"
    assert world.sessions.ceilings().budget_usd is None


def test_a_budget_without_a_period_is_a_day(world):
    c = set_(world, budget_usd=5)
    assert (c.budget_usd, c.period) == (5, "day")


def test_a_budget_is_kept_when_the_cap_is_set_and_the_cap_when_the_budget_is(world):
    set_(world, cap=3)
    set_(world, budget_usd=5, period="month")
    c = set_(world, reset_cap=True)
    assert (c.cap_source, c.budget_usd, c.period) == ("default", 5, "month")
    assert set_(world, cap=2, no_budget=True).budget_usd is None
    both = set_(world, cap=3, budget_usd=7, period="week")
    assert (both.cap, both.cap_source, both.budget_usd, both.period) == (3, "ledger", 7, "week")


@pytest.mark.parametrize("usd", [0.0, 0.001, -1.0, float("nan"), float("inf")])
def test_a_budget_needs_a_positive_amount(world, usd):
    assert kind_of(lambda: set_(world, budget_usd=usd)) == (Kind.INVALID, "BUDGET")
    assert world.sessions.ceilings().budget_usd is None  # nothing was written


def test_a_budget_needs_a_known_period(world):
    assert kind_of(lambda: set_(world, budget_usd=5, period="year")) == (Kind.INVALID, "PERIOD")
    assert world.sessions.ceilings().budget_usd is None


@pytest.mark.parametrize(
    "ask",
    [{"budget_usd": 5, "no_budget": True}, {"period": "week"}, {"period": "week", "no_budget": True}],
)
def test_a_budget_asked_both_ways_or_a_period_alone_is_invalid(world, ask):
    assert kind_of(lambda: set_(world, **ask)) == (Kind.INVALID, "CEILINGS")


def test_a_session_cannot_set_a_budget_but_reads_it(world):
    asker = Caller("session", "some-session")
    assert kind_of(lambda: world.sessions.set_ceilings(SetCeilings(budget_usd=5), asker)) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert world.sessions.ceilings().budget_usd is None


def test_a_ledger_migrated_from_v8_has_no_budget(tmp_path):
    old = Ledger(tmp_path / "old.sqlite", MIGRATIONS[: MIGRATIONS.index(session.SCHEMA_V9)], migrate=True)  # as it was before the budget
    old.db.execute("INSERT INTO session_ceilings (id, cap) VALUES (1, 3)")  # a cap was set: it stays
    old.db.commit()
    old.db.close()
    migrated = open_ledger(tmp_path / "old.sqlite", migrate=True)
    s = Brick(migrated, FakeAgent(), media=tmp_path)
    c = s.ceilings()
    assert (c.cap, c.cap_source, c.budget_usd) == (3, "ledger", None)


def test_the_budget_is_bound_by_the_ledgers_constraints(world):
    for column, value in (("budget_usd", 0), ("budget_period", "year")):
        with pytest.raises(sqlite3.IntegrityError):
            world.ledger.db.execute(f"INSERT INTO session_ceilings (runner, {column}) VALUES ('', ?)", (value,))
