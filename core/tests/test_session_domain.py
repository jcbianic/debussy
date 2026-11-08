import pytest

from debussy.domain import session as d
from debussy.domain import session_gates as g


def entry(**kw):
    return d.SessionEntry(**{"id": "s1", "name": "alpha", "status": "held", "started_at": "t0", **kw})


def run(n, status, cost=None, ended=None):
    return d.Run(id=f"r{n}", session="s1", n=n, status=status, started_at=f"t{n}", cost_usd=cost, ended_at=ended)


def test_caller_sender_is_derived_from_its_kind():
    assert d.Caller().sender == "director"
    assert d.Caller("session", session="beta").sender == "beta"
    assert d.engine("sweep").sender == "sweep"
    assert d.Caller("engine").sender == "engine"


def test_caller_kind_is_checked():
    with pytest.raises(ValueError):
        d.Caller("stranger")


@pytest.mark.parametrize("name,ok", [("a", True), ("card-12", True), ("a.b_c-1", True), ("", False), ("-a", False),
                                     ("A", False), ("a b", False), ("é", False), ("a" * 64, True), ("a" * 65, False)])
def test_valid_name(name, ok):
    assert d.valid_name(name) is ok


def test_statuses_are_checked():
    with pytest.raises(ValueError):
        d.Run(id="r", session="s", n=1, status="paused", started_at="t")
    with pytest.raises(ValueError):
        entry(status="paused")
    with pytest.raises(ValueError):
        d.Message("s", "t", "x", "b", state="read")


def test_run_live_and_session_closed_properties():
    assert run(1, "starting").live and run(1, "running").live and not run(1, "done").live
    assert not entry().closed and entry(closed_at="t").closed


def test_rollup_of_no_run_is_held():
    assert d.rollup([]) == ("held", None, 0.0)


def test_rollup_takes_the_latest_run_and_sums_the_cost():
    runs = [run(1, "done", 0.25, "e1"), run(2, "done", 0.5, "e2")]
    assert d.rollup(runs) == ("done", "e2", 0.75)
    assert d.rollup([run(1, "done", 0.1, "e1"), run(2, "running", 0.2)]) == ("running", None, pytest.approx(0.3))
    assert d.rollup([run(2, "failed", None, "e2"), run(1, "done", 0.1, "e1")])[0] == "failed"   # by n, not by order


def test_close_is_idempotent_and_keeps_the_first_closure():
    first = d.close(entry(), "t1", d.Caller(), "why")
    again = d.close(first, "t2", d.engine("x"), "other")
    assert first.closed and again == first and again.closed_reason == "why"


@pytest.mark.parametrize("alive,rc,error,want", [(True, None, False, "running"), (True, 0, False, "running"), (False, None, False, "lost"),
                                                 (False, 0, False, "done"), (False, 0, True, "failed"), (False, 1, False, "failed")])
def test_settled(alive, rc, error, want):
    assert d.settled(alive, rc, error) == want


# ---- gates

def test_admit_goes_when_nothing_objects():
    assert g.admit(g.Ask(), g.Facts()) == g.Go()


def test_a_closed_session_is_refused():
    assert g.admit(g.Ask(closed=True), g.Facts()) == g.Refused("CLOSED", "la session est fermée")


def test_pause_refuses():
    v = g.admit(g.Ask(), g.Facts(paused=True))
    assert isinstance(v, g.Refused) and v.code == "PAUSE"


def test_capacity_holds_at_the_cap_and_not_below():
    assert isinstance(g.admit(g.Ask(), g.Facts(running=4, cap=4)), g.Held)
    assert g.admit(g.Ask(), g.Facts(running=3, cap=4)) == g.Go()


def test_hard_gates_come_before_soft_ones():
    v = g.admit(g.Ask(), g.Facts(paused=True, running=9, cap=1))
    assert isinstance(v, g.Refused)
    assert isinstance(g.admit(g.Ask(closed=True), g.Facts(paused=True)), g.Refused)
    assert g.admit(g.Ask(closed=True), g.Facts(paused=True)).code == "CLOSED"
