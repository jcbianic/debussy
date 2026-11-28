"""The Session brick's pure rules: names, owners, the target of a tell, archiving, the roll-up, a run's end; and the gates."""

import pytest

from debussy.kernel.caller import DIRECTOR, Caller, Party, engine, key, shown
from debussy.kernel.errors import DomainError, Kind
from debussy.session import gates as g
from debussy.session import model as d


def entry(**kw):
    return d.SessionEntry(**{"id": "s1", "name": "alpha", "started_at": "t0", **kw})


def run(n, status, cost=None, ended=None):
    return d.Run(id=f"r{n}", session="s1", n=n, status=status, started_at=f"t{n}", cost_usd=cost, ended_at=ended)


@pytest.mark.parametrize(
    ("name", "ok"),
    [
        ("a", True),
        ("lead-12", True),
        ("a.b_c-1", True),
        ("", False),
        ("-a", False),
        ("A", False),
        ("a b", False),
        ("é", False),
        ("a" * 64, True),
        ("a" * 65, False),
    ],
)
def test_valid_name(name, ok):
    assert d.valid_name(name) is ok


def test_run_live_and_session_archived():
    assert run(1, "starting").live and run(1, "running").live and not run(1, "done").live
    assert not entry().archived and entry(archived_at="t").archived


# ---- owners


@pytest.mark.parametrize(
    ("text", "owner"),
    [
        ("director", d.Owner()),
        ("external", d.Owner("external")),
        ("ticket:12", d.Owner("ticket", "12")),  # something of another brick: kept as given, never read
        ("batch-2:self", d.Owner("batch-2", "self")),
        ("session:alpha", d.Owner("session", "alpha")),
    ],
)
def test_parse_owner(text, owner):
    assert d.parse_owner(text) == owner


@pytest.mark.parametrize(
    "text", ["", "ticket", "ticket:", "director:x", "external:y", "Director", "engine:sweep", "Ticket:1", "1x:2", "session:"]
)
def test_parse_owner_refuses_what_is_not_an_owner(text):
    with pytest.raises(ValueError, match="owner"):
        d.parse_owner(text)


def test_the_default_owner_follows_the_caller():
    assert d.default_owner(DIRECTOR) == d.Owner("director")
    assert d.default_owner(Caller("session", "s9")) == d.Owner("session", "s9")
    assert d.default_owner(engine("schedule")) == d.Owner("external")


def test_a_party_has_one_key_and_is_shown_by_its_name_when_it_is_a_session():
    parties: list[Party] = [
        DIRECTOR,
        d.Owner("external"),
        d.Owner("ticket", "12"),
        engine("sweep"),
        Caller("session", "s9"),
        d.Owner("session", "s9"),
    ]
    assert [key(p) for p in parties] == ["director", "external", "ticket:12", "engine:sweep", "s9", "s9"]
    names = {"s9": "alpha"}
    assert [shown(p, names) for p in parties] == ["director", "external", "ticket:12", "engine:sweep", "alpha", "alpha"]
    assert shown(Caller("session", "s0"), names) == "s0"  # a session whose name is not known: its id


# ---- what a tell speaks to


def test_target_is_the_session_found_archived_or_not():
    assert d.target("alpha", entry(), starting=False) == entry()
    assert d.target("alpha", entry(archived_at="t"), starting=False) == entry(archived_at="t")


def test_target_is_a_new_session_with_start_options_for_a_free_name():
    assert d.target("alpha", None, starting=True) is None
    assert d.target("alpha", entry(archived_at="t"), starting=True) is None  # archived: the name is free


@pytest.mark.parametrize(
    ("name", "found", "starting", "kind", "code"),
    [
        ("", None, True, Kind.INVALID, "NAME"),
        ("", None, False, Kind.INVALID, "NAME"),
        ("alpah", None, False, Kind.NOT_FOUND, "UNKNOWN"),
        ("Not Valid", None, True, Kind.INVALID, "NAME"),
        ("alpha", entry(), True, Kind.REFUSED, "EXISTS"),
        ("s1", entry(archived_at="t"), True, Kind.REFUSED, "EXISTS"),  # found by its uuid, not by this name
    ],
)
def test_target_refuses(name, found, starting, kind, code):
    with pytest.raises(DomainError) as e:
        d.target(name, found, starting)
    assert (e.value.kind, e.value.code) == (kind, code)


# ---- archiving, roll-up, a run's end


def test_archive_is_idempotent_and_keeps_the_first_archiving():
    first = d.archive(entry(), "t1", "why")
    assert first.archived and first.archived_reason == "why" and d.archive(first, "t2", "other") == first


def test_rollup_of_no_run_is_held():
    assert d.rollup([]) == ("held", None, 0.0)


def test_rollup_takes_the_latest_run_and_sums_the_cost():
    assert d.rollup([run(1, "done", 0.25, "e1"), run(2, "done", 0.5, "e2")]) == ("done", "e2", 0.75)
    status, ended, cost = d.rollup([run(1, "done", 0.1, "e1"), run(2, "running", 0.2)])
    assert (status, ended) == ("running", None) and cost == pytest.approx(0.3)
    assert d.rollup([run(2, "failed", None, "e2"), run(1, "done", 0.1, "e1")])[0] == "failed"  # by n, not by order


@pytest.mark.parametrize(
    ("alive", "rc", "error", "want"),
    [
        (True, None, False, "running"),
        (True, 0, False, "running"),
        (False, None, False, "lost"),
        (False, 0, False, "done"),
        (False, 0, True, "failed"),
        (False, 1, False, "failed"),
    ],
)
def test_settled(alive, rc, error, want):
    assert d.settled(alive, rc, error) == want


# ---- gates


def test_admit_goes_when_nothing_objects():
    assert g.admit(g.Facts()) == g.Go()


def test_pause_refuses():
    v = g.admit(g.Facts(paused=True))
    assert isinstance(v, g.Refused) and v.code == "PAUSE"


def test_capacity_holds_at_the_cap_and_not_below():
    assert isinstance(g.admit(g.Facts(running=4, cap=4)), g.Held)
    assert g.admit(g.Facts(running=3, cap=4)) == g.Go()


def test_a_held_verdict_says_its_code_its_reason_and_its_own_stamp():
    for facts, code in (
        (g.Facts(running=4, cap=4), "CAPACITY"),
        (g.Facts(budget=1.0, spent=2.0), "BUDGET"),
        (g.Facts(pace="le quota file trop vite"), "PACE"),
    ):
        v = g.admit(facts)
        assert isinstance(v, g.Held)
        assert (v.code, bool(v.why), v.at) == (code, True, "")  # the stamp is the verdict's own: none of these gates has one


def test_the_gates_keep_their_order_when_several_object():
    for facts, code in (
        (g.Facts(running=4, cap=4, budget=1.0, spent=2.0, pace="vite"), "CAPACITY"),
        (g.Facts(budget=1.0, spent=2.0, pace="vite"), "BUDGET"),
    ):
        v = g.admit(facts)
        assert isinstance(v, g.Held) and v.code == code


def test_hard_gates_come_before_soft_ones():
    assert isinstance(g.admit(g.Facts(paused=True, running=9, cap=1)), g.Refused)
