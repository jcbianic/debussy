"""The ceilings of the Session brick: the cap on the runs of this machine is a value of the ledger, read at each decision of the
CAPACITY barrier and set by the Director without a restart (ADR 0049). Through `Sessions`, on a FakeAgent and an in-memory ledger."""

import sqlite3

import pytest

from debussy import session
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.schema import MIGRATIONS, open_ledger
from debussy.session import FakeAgent, SetCeilings, Start, Tell
from debussy.session import Sessions as Brick

START = Start(cwd="/w", model="sonnet")


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def tell(w, name, text="x"):
    return w.sessions.tell(Tell(name=name, text=text, start=START))


def test_the_cap_comes_from_the_environment_then_from_four(tmp_path):
    fresh = open_ledger(":memory:")
    default = Brick(fresh, FakeAgent(), media=tmp_path)
    assert (default.ceilings().cap, default.ceilings().cap_source) == (4, "default")
    from_env = Brick(fresh, FakeAgent(), media=tmp_path, cap=6, cap_from_env=True)
    c = from_env.ceilings()
    assert (c.cap, c.cap_source, c.cap_min, c.cap_max) == (6, "env", 1, 99)
    assert from_env.capacity().cap == 6


def test_a_cap_set_applies_to_the_next_decision_without_a_restart(world):
    small = type(world)(cap=1)
    tell(small, "a")
    held = tell(small, "b")
    assert (held.outcome, small.sessions.get("b").session.status) == ("held", "held")
    set_ = small.sessions.set_ceilings(SetCeilings(cap=2), DIRECTOR)
    assert (set_.cap, set_.cap_source) == (2, "ledger") and small.sessions.capacity().cap == 2
    small.sessions.sweep()
    assert small.sessions.get("b").session.status == "starting"  # the pass delivered it: the barrier read the ledger's cap


def test_the_pass_reads_an_owner_s_word_only_for_the_sessions_the_cap_lets_through(world):
    small = type(world)(cap=1)
    tell(small, "a")
    tell(small, "b")
    tell(small, "c")
    asked: list[str] = []
    small.terms_of = lambda owner, role: asked.append(owner)  # what an owner says may read its files: none read for nothing
    small.sessions.sweep()
    assert asked == []  # the cap is reached: no word is read for the two that wait
    small.agent.finish(small.agent.launches[0][0].run)
    small.sessions.sweep()
    assert len(asked) == 1 and small.sessions.get("b").session.status == "starting" and small.sessions.get("c").session.status == "held"


def test_the_pass_reads_what_holds_a_runner_once_however_many_of_its_sessions_wait(world):
    small = type(world)(cap=1)
    tell(small, "a")

    def swept(n: int) -> int:
        for i in range(n):
            tell(small, f"w{n}-{i}")
        small.sessions.sweep()  # writes what holds each: the pass after it only reads
        with small.ledger.metered() as took:
            small.sessions.sweep()
        return int(took.statements)

    one, ten = swept(1), swept(10)
    assert one == ten  # the cap and the runs it counts are read for the runner, not for each session it holds


def test_a_place_the_pass_fills_is_counted_for_the_next_session_that_waits(world):
    small = type(world)(cap=2)
    tell(small, "a")
    tell(small, "b")
    tell(small, "c")
    tell(small, "d")
    small.agent.finish(small.agent.launches[0][0].run)
    small.sessions.sweep()
    assert [small.sessions.get(n).session.status for n in ("c", "d")] == ["starting", "held"]  # one place freed, one filled
    assert small.sessions.capacity().running == 2


def test_lowering_the_cap_stops_nobody_but_holds_the_next(world):
    tell(world, "a")
    tell(world, "b")
    world.sessions.set_ceilings(SetCeilings(cap=1), DIRECTOR)
    assert world.sessions.capacity().running == 2  # what runs keeps running
    assert tell(world, "c").outcome == "held"


def test_resetting_the_cap_hands_back_to_the_environment(tmp_path):
    ledger = open_ledger(":memory:")
    s = Brick(ledger, FakeAgent(), media=tmp_path, cap=6, cap_from_env=True)
    s.set_ceilings(SetCeilings(cap=2), DIRECTOR)
    assert (s.ceilings().cap, s.ceilings().cap_source) == (2, "ledger")
    back = s.set_ceilings(SetCeilings(reset_cap=True), DIRECTOR)
    assert (back.cap, back.cap_source) == (6, "env")


@pytest.mark.parametrize("cap", [0, 100, -1])
def test_a_cap_out_of_bounds_is_invalid(world, cap):
    assert kind_of(lambda: world.sessions.set_ceilings(SetCeilings(cap=cap), DIRECTOR)) == (Kind.INVALID, "CAP")
    assert world.sessions.ceilings().cap_source == "default"  # nothing was written


def test_a_request_that_sets_nothing_or_both_is_invalid(world):
    assert kind_of(lambda: world.sessions.set_ceilings(SetCeilings(), DIRECTOR)) == (Kind.INVALID, "CEILINGS")
    assert kind_of(lambda: world.sessions.set_ceilings(SetCeilings(cap=2, reset_cap=True), DIRECTOR)) == (Kind.INVALID, "CEILINGS")


def test_a_session_cannot_set_a_ceiling_but_reads_it(world):
    asker = Caller("session", "some-session")
    assert kind_of(lambda: world.sessions.set_ceilings(SetCeilings(cap=2), asker)) == (Kind.REFUSED, "DIRECTOR_ONLY")
    assert world.sessions.ceilings().cap_source == "default"
    assert world.sessions.ceilings().cap == 4  # reading is open to all: there is no caller to give


def test_a_ceiling_is_read_and_written_in_one_transaction(tmp_path):
    path = tmp_path / "debussy.sqlite"
    one = Brick(open_ledger(path, migrate=True), FakeAgent(), media=tmp_path)
    other = Brick(open_ledger(path, migrate=True), FakeAgent(), media=tmp_path)  # a second process on the same file
    one.set_ceilings(SetCeilings(cap=3), DIRECTOR)
    assert other.ceilings().cap == 3  # no stale read: the file is the truth
    other.set_ceilings(SetCeilings(cap=5), DIRECTOR)
    assert one.capacity().cap == 5


def test_a_ledger_migrated_from_v7_keeps_its_behaviour(tmp_path):
    path = tmp_path / "debussy.sqlite"
    Ledger(path, MIGRATIONS[: MIGRATIONS.index(session.SCHEMA_V8)], migrate=True)  # a ledger as it was before the ceilings (the brick's V7)
    migrated = open_ledger(path, migrate=True)
    assert migrated.db.execute("SELECT COUNT(*) FROM session_ceilings").fetchone()[0] == 0
    s = Brick(migrated, FakeAgent(), media=tmp_path, cap=6, cap_from_env=True)
    assert (s.ceilings().cap, s.ceilings().cap_source) == (6, "env")


def test_the_why_of_a_refusal_is_said_in_french(world):
    with pytest.raises(DomainError) as out:
        world.sessions.set_ceilings(SetCeilings(cap=100), DIRECTOR)
    assert out.value.why == "le plafond de sessions va de 1 à 99, pas 100"
    with pytest.raises(DomainError) as refused:
        world.sessions.set_ceilings(SetCeilings(cap=3), Caller("session", "x"))
    assert refused.value.why == "seul le Directeur règle les plafonds"


@pytest.mark.parametrize("raw", ["0", "100", "-2", "six", ""])
def test_a_cap_of_the_environment_out_of_bounds_stops_the_start_and_names_the_variable(tmp_path, raw):
    settings = Settings(home=None, runtime=tmp_path, env={"DEBUSSY_CAP": raw})
    with pytest.raises(DomainError) as e:
        session.wire(open_ledger(":memory:"), settings)
    assert (e.value.kind, e.value.code) == (Kind.INVALID, "CAP") and "DEBUSSY_CAP" in e.value.why


def test_the_cap_of_the_environment_is_in_force_when_none_is_set(tmp_path):
    settings = Settings(home=None, runtime=tmp_path, env={"DEBUSSY_CAP": "7"})
    s = session.wire(open_ledger(":memory:"), settings)
    assert (s.ceilings().cap, s.ceilings().cap_source) == (7, "env")


@pytest.mark.parametrize("cap", [0, 100])
def test_the_hard_bound_is_the_ledgers_constraint(tmp_path, cap):
    ledger = open_ledger(":memory:")
    with pytest.raises(sqlite3.IntegrityError):
        ledger.db.execute("INSERT INTO session_ceilings (runner, cap) VALUES ('', ?)", (cap,))


def test_the_single_row_ceilings_become_the_hub_s(tmp_path):
    path = tmp_path / "old.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(session.SCHEMA_V25)], migrate=True)  # as it was before the ceilings per runner
    old.db.execute(
        "INSERT INTO session_ceilings (id, cap, budget_usd, budget_period, recomputed, recomputed_at) VALUES (1, 3, 12.5, 'week', 1, '2026-11-01T00:00:00Z')"
    )
    old.db.commit()
    old.db.close()
    migrated = open_ledger(path, migrate=True)
    s = Brick(migrated, FakeAgent(), media=tmp_path)
    c = s.ceilings()
    assert (c.runner, c.cap, c.cap_source, c.budget_usd, c.period, c.set_by) == ("", 3, "ledger", 12.5, "week", "")
    assert migrated.db.execute("SELECT runner, recomputed, recomputed_at FROM session_ceilings").fetchall()[0][:] == (
        "",
        1,
        "2026-11-01T00:00:00Z",
    )
    assert migrated.db.execute("SELECT COUNT(*) FROM session_ceilings").fetchone()[0] == 1
