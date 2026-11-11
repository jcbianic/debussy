"""The ceilings of the Session brick: the cap on the runs of this machine is a value of the ledger, read at each decision of the
CAPACITY gate and set by the Director without a restart (ADR 0045). Through `Sessions`, on a FakeAgent and an in-memory ledger."""

import pytest

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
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
    assert small.sessions.get("b").session.status == "starting"  # the pass delivered it: the gate read the ledger's cap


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
    one = Brick(open_ledger(path), FakeAgent(), media=tmp_path)
    other = Brick(open_ledger(path), FakeAgent(), media=tmp_path)  # a second process on the same file
    one.set_ceilings(SetCeilings(cap=3), DIRECTOR)
    assert other.ceilings().cap == 3  # no stale read: the file is the truth
    other.set_ceilings(SetCeilings(cap=5), DIRECTOR)
    assert one.capacity().cap == 5


def test_a_ledger_migrated_from_v7_keeps_its_behaviour(tmp_path):
    path = tmp_path / "debussy.sqlite"
    Ledger(path, MIGRATIONS[:39])  # a ledger as it was before the ceilings
    migrated = open_ledger(path)
    assert migrated.db.execute("SELECT COUNT(*) FROM session_ceilings").fetchone()[0] == 0
    s = Brick(migrated, FakeAgent(), media=tmp_path, cap=6, cap_from_env=True)
    assert (s.ceilings().cap, s.ceilings().cap_source) == (6, "env")
