"""What a session of an agent costs, through `AgentTrace.costs`: a session alone, counted whole on the day it started, in a window
of days, of the assignments of one version; and the pure distribution and series under it."""

import pytest

from debussy.agent import AgentCosts, AssignmentTell, Birth
from debussy.agent import model as d
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError
from debussy.session import Start, Tell


def test_the_distribution_of_costs_has_its_mean_its_median_its_p90_and_bars_that_sum_to_the_count():
    x = d.distribution([1, 1, 2, 5])
    assert (x.count, x.mean_usd, x.median_usd) == (4, 2.25, 1.5)
    assert x.p90_usd == 4.1
    assert sum(b.count for b in x.histogram) == 4
    assert (x.histogram[0].low, x.histogram[-1].high) == (1, 5)


def test_ten_costs_make_bars_whose_bounds_are_computed_and_whose_counts_sum_to_ten():
    x = d.distribution([float(n) for n in range(1, 11)])
    assert (len(x.histogram), x.median_usd, x.mean_usd) == (3, 5.5, 5.5)
    assert [b.count for b in x.histogram] == [3, 3, 4]
    assert all(a.high == b.low for a, b in zip(x.histogram, x.histogram[1:], strict=False))


def test_equal_costs_make_one_bar_and_no_cost_none():
    assert [(b.low, b.high, b.count) for b in d.distribution([2.0, 2.0]).histogram] == [(2.0, 2.0, 2)]
    nothing = d.distribution([])
    assert (nothing.count, nothing.mean_usd, nothing.median_usd, nothing.p90_usd, nothing.histogram) == (0, 0.0, 0.0, 0.0, ())


def test_the_series_has_a_point_for_every_day_of_the_window_the_empty_ones_too():
    points = [("2026-11-08T23:59:59Z", 1.0), ("2026-11-08T01:00:00Z", 0.5), ("2026-11-10T10:00:00Z", 2.0)]
    got = d.series(points, "2026-11-07", "2026-11-10")
    assert [(x.day, x.sessions, x.cost_usd) for x in got] == [
        ("2026-11-07", 0, 0.0),
        ("2026-11-08", 2, 1.5),
        ("2026-11-09", 0, 0.0),
        ("2026-11-10", 1, 2.0),
    ]
    assert d.series(points, "", "2026-11-09")[0].day == "2026-11-08"
    assert d.series([], "2026-11-07", "2026-11-10") == []


def test_the_window_is_30_days_up_to_today_by_default_open_when_since_is_empty_and_never_backwards():
    assert d.window(None, None, "2026-11-30T10:00:00Z") == ("2026-11-01", "2026-11-30")
    assert d.window("", "2026-11-05", "2026-11-30T10:00:00Z") == ("", "2026-11-05")
    assert d.window("2026-11-01", None, "2026-11-30T10:00:00Z") == ("2026-11-01", "2026-11-30")
    for since, until in (("2026-11-09", "2026-11-08"), ("hier", None)):
        with pytest.raises(DomainError) as e:
            d.window(since, until, "2026-11-30T10:00:00Z")
        assert (e.value.kind, e.value.code) == ("invalid", "WINDOW")


def lead(world, n, day, cost, role="lead"):
    """An assignment `lead-n` whose only session started on `day` and cost `cost`."""
    world.at = f"{day}T10:00:00Z"
    told = world.assignments.tell(AssignmentTell(name=f"lead-{n}", text="x", birth=Birth(role=role, owner=f"ticket:{n}")), DIRECTOR)
    world.agent.finish(told.run, cost=cost)
    world.sessions.sweep()


def declare(world, text):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / "lead.toml").write_text(text)


def costs(world, **window: str | int) -> AgentCosts:
    world.at = "2026-11-12T10:00:00Z"
    got: AgentCosts = world.assignments.trace.costs("lead", **window)
    return got


def test_ten_sessions_of_known_costs_give_their_mean_median_p90_histogram_and_series(world):
    for n in range(1, 11):
        lead(world, n, f"2026-11-{n:02d}", float(n))
    got = costs(world)
    s = got.sessions
    assert (s.count, s.mean_usd, s.median_usd, s.p90_usd) == (10, 5.5, 5.5, 9.1)
    assert sum(b.count for b in s.histogram) == 10
    assert (got.since, got.until) == ("2026-10-14", "2026-11-12")
    assert sum(x.sessions for x in got.series) == 10 and sum(x.cost_usd for x in got.series) == 55
    assert len(got.series) == 30


def test_a_session_is_counted_on_the_day_it_started_and_only_the_window_is_read(world):
    lead(world, 1, "2026-09-01", 4.0)
    lead(world, 2, "2026-11-05", 1.0)
    lead(world, 3, "2026-11-11", 3.0)
    assert costs(world).sessions.count == 2
    assert costs(world, since="").sessions.count == 3
    got = costs(world, since="2026-11-06", until="2026-11-11")
    assert (got.sessions.count, got.sessions.mean_usd, got.since, got.until) == (1, 3.0, "2026-11-06", "2026-11-11")
    assert (got.series[0].day, got.series[-1].day, len(got.series)) == ("2026-11-06", "2026-11-11", 6)
    assert costs(world, since="", until="2026-09-01").series[0].day == "2026-09-01"


def test_filtering_by_version_reads_the_sessions_of_the_assignments_born_of_it(world):
    declare(world, 'skills = ["tdd"]\n')
    lead(world, 1, "2026-11-08", 1.0)
    declare(world, 'skills = ["tdd", "pr"]\n')
    lead(world, 2, "2026-11-09", 3.0)
    lead(world, 3, "2026-11-10", 5.0)
    assert [costs(world, version=v).sessions.mean_usd for v in (1, 2)] == [1.0, 4.0]
    assert costs(world, version=2).version == 2
    with pytest.raises(DomainError) as e:
        costs(world, version=3)
    assert (e.value.kind, e.value.code) == ("not_found", "VERSION")


def test_ten_sessions_give_the_usual_range_of_hampel_computed_by_hand_and_its_need(world):
    for n in range(1, 11):
        lead(world, n, f"2026-11-{n:02d}", float(n))
    u = costs(world).sessions.usual
    # median 5.5, median absolute deviation 2.5, spread 3 * 1.4826 * 2.5 = 11.1195
    assert (u.n, u.need) == (10, 8)
    assert u.low == pytest.approx(-5.6195) and u.high == pytest.approx(16.6195)


def test_a_session_out_of_the_window_is_not_in_the_usual_range_and_a_version_counts_its_own(world):
    declare(world, 'skills = ["tdd"]\n')
    lead(world, 0, "2026-09-01", 99.0)
    for n in range(1, 4):
        lead(world, n, f"2026-11-{n:02d}", 1.0)
    declare(world, 'skills = ["tdd", "pr"]\n')
    for n in range(4, 13):
        lead(world, n, f"2026-11-{n:02d}", 2.0)
    assert costs(world).sessions.usual.n == 12
    both = costs(world, version=2).sessions.usual
    assert (both.n, both.low, both.high) == (9, 2.0, 2.0)  # a null deviation: [m, m]
    assert costs(world, version=1).sessions.usual.n == 3


def test_under_eight_sessions_there_is_no_usual_range_and_with_none_n_is_zero(world):
    for n in range(1, 8):
        lead(world, n, f"2026-11-{n:02d}", float(n))
    u = costs(world).sessions.usual
    assert (u.low, u.high, u.n, u.need) == (None, None, 7, 8)
    nothing = costs(world, since="2026-11-12").sessions.usual
    assert (nothing.low, nothing.high, nothing.n) == (None, None, 0)


def test_a_long_right_tail_gives_a_negative_low_bound_kept_as_it_is(world):
    for n, cost in enumerate([0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 9.0], 1):
        lead(world, n, f"2026-11-{n:02d}", cost)
    u = costs(world).sessions.usual
    assert u.low is not None and u.low == pytest.approx(-0.16195) and u.high == pytest.approx(2.06195)


def test_an_agent_the_sessions_of_which_started_nothing_in_the_window_reads_zeros_and_an_unknown_one_is_not_found(world):
    lead(world, 1, "2026-09-01", 1.0)
    got = costs(world)
    assert (got.sessions.count, got.sessions.mean_usd, got.sessions.histogram, got.series) == (0, 0.0, [], [])
    for id in ("nobody", "Bad Id"):
        with pytest.raises(DomainError) as e:
            world.assignments.trace.costs(id)
        assert e.value.kind in ("not_found", "invalid")


def delegate(world, name, role, to, cost, day="2026-11-10"):
    """An assignment `name` of `role`, given by the assignment `to`, whose only session cost `cost`."""
    world.at = f"{day}T11:00:00Z"
    told = world.assignments.tell(AssignmentTell(name=name, text="x", birth=Birth(role=role, owner=f"assignment:{to}")), DIRECTOR)
    world.agent.finish(told.run, cost=cost)
    world.sessions.sweep()


def delegating(world):
    """`lead` (assignment 1, $2) delegates to three agents: two reviews ($1, $3), a text ($5) and a test ($2) which itself has a review
    given ($1) — a delegation whose tree is $3."""
    lead(world, 1, "2026-11-10", 2.0)
    delegate(world, "review-a", "reviewer", 1, 1.0)
    delegate(world, "review-b", "reviewer", 1, 3.0)
    delegate(world, "text", "writer", 1, 5.0)
    delegate(world, "check", "tester", 1, 2.0)
    delegate(world, "review-c", "reviewer", 5, 1.0)


def test_an_agent_that_delegates_to_three_agents_reads_what_each_cost_its_trees_without_counting_twice(world):
    delegating(world)
    got = costs(world)
    by = {x.agent: x for x in got.delegations}
    assert list(by) == ["writer", "reviewer", "tester"]
    assert [(x.count, x.cost_usd, x.mean_usd) for x in by.values()] == [(1, 5.0, 5.0), (2, 4.0, 2.0), (1, 3.0, 3.0)]
    assert (got.own_usd, got.delegated_usd) == (2.0, 12.0)
    assert [round(x.share, 4) for x in by.values()] == [0.3571, 0.2857, 0.2143]
    assert round(got.own_usd + got.delegated_usd, 4) == 14.0 and sum(x.cost_usd for x in got.delegations) == got.delegated_usd


@pytest.mark.proves("393:C6")
def test_a_delegation_line_carries_the_title_of_the_agent_given_the_work_and_none_when_it_has_none(world):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / "writer.toml").write_text('title = "Rédactrice"\ndescription = "Écrit."\n')
    delegating(world)
    by = {x.agent: x for x in costs(world).delegations}
    assert (by["writer"].title, by["writer"].description) == ("Rédactrice", "Écrit.")
    assert (by["reviewer"].title, by["reviewer"].description) == ("", "")


def test_a_delegation_is_counted_on_the_day_it_was_given_and_filtered_by_the_version_of_the_agent_that_gave_it(world):
    declare(world, 'skills = ["tdd"]\n')
    lead(world, 1, "2026-11-08", 1.0)
    delegate(world, "old", "reviewer", 1, 5.0, "2026-09-01")
    declare(world, 'skills = ["tdd", "pr"]\n')
    lead(world, 2, "2026-11-09", 1.0)
    delegate(world, "new", "writer", 3, 2.0, "2026-11-09")
    assert [x.agent for x in costs(world).delegations] == ["writer"]
    assert [x.agent for x in costs(world, since="").delegations] == ["reviewer", "writer"]
    assert [x.agent for x in costs(world, since="", version=1).delegations] == ["reviewer"]
    assert [x.agent for x in costs(world, version=1).delegations] == []


def test_an_agent_that_delegates_to_nobody_reads_its_own_cost_alone(world):
    lead(world, 1, "2026-11-10", 2.0)
    got = costs(world)
    assert (got.delegations, got.own_usd, got.delegated_usd) == ([], 2.0, 0.0)


def test_what_an_agent_gives_to_its_own_role_is_its_own_not_a_delegation(world):
    lead(world, 1, "2026-11-10", 2.0)
    delegate(world, "again", "lead", 1, 3.0)
    got = costs(world)
    assert (got.delegations, got.own_usd) == ([], 5.0)


def nested(world):
    """`lead-1` (assignment 1, $1) gave `writer` (2, $2, with a sub-session of $0.5), which gave `lead-b` (3, $4), which gave
    `reviewer` (4, $8), which gave `tester` (5, $16); and `lead-1` gave a `tester` (6) that never had a session."""
    lead(world, 1, "2026-11-10", 1.0)
    delegate(world, "writer", "writer", 1, 2.0)
    delegate(world, "lead-b", "lead", 2, 4.0)
    delegate(world, "reviewer", "reviewer", 3, 8.0)
    delegate(world, "tester", "tester", 4, 16.0)
    world.at = "2026-11-10T11:00:00Z"
    world.ledger.db.execute(
        "INSERT INTO assignments (name, born_at, role, owner_kind, owner_ref, requester_kind) VALUES ('idle', ?, 'tester', 'assignment', '1', 'director')",
        (world.at,),
    )
    writer = world.sessions.find(owners=["assignment:2"], archived=None)[0]
    told = world.sessions.tell(Tell(name="sub", text="x", start=Start(cwd="/w", owner=f"session:{writer.name}")), DIRECTOR)
    world.agent.finish(told.run, cost=0.5)
    world.sessions.sweep()


def test_nested_roots_and_a_sub_session_are_read_to_the_same_trees_whatever_the_query_that_reads_them(world):
    nested(world)
    got = costs(world)
    by = {x.agent: x for x in got.delegations}
    # writer's tree: 2 + 0.5 + 4 + 8 + 16; reviewer's (given by lead-b, itself a lead): 8 + 16; the idle tester's: nothing
    assert [(x.agent, x.count, x.cost_usd) for x in by.values()] == [("writer", 1, 30.5), ("reviewer", 1, 24.0), ("tester", 1, 0.0)]
    assert (got.own_usd, got.delegated_usd) == (5.0, 54.5)


def queries(world, act) -> list[str]:
    """The statements `act` sent to the ledger."""
    sent: list[str] = []
    world.ledger.db.set_trace_callback(sent.append)
    try:
        act()
    finally:
        world.ledger.db.set_trace_callback(None)
    return [s for s in sent if s.lstrip().upper().startswith(("SELECT", "WITH"))]


def test_the_queries_of_costs_do_not_depend_on_the_number_of_sessions(world):
    for n in range(1, 3):
        lead(world, n, "2026-11-08", 1.0)
    few = len(queries(world, lambda: costs(world)))
    for n in range(3, 9):
        lead(world, n, "2026-11-09", 2.0)
    assert len(queries(world, lambda: costs(world))) == few
    assert costs(world).sessions.count == 8


def test_points_are_the_sessions_of_the_window_oldest_first_with_their_id_and_follow_the_version_filter(world):
    declare(world, 'skills = ["tdd"]\n')
    lead(world, 0, "2026-09-01", 99.0)
    lead(world, 1, "2026-11-03", 1.5)
    declare(world, 'skills = ["tdd", "pr"]\n')
    lead(world, 2, "2026-11-01", 2.5)
    lead(world, 3, "2026-11-09", 0.5)
    got = costs(world)
    assert [(p.at[:10], p.cost_usd) for p in got.points] == [("2026-11-01", 2.5), ("2026-11-03", 1.5), ("2026-11-09", 0.5)]
    assert len(got.points) == got.sessions.count
    assert all(p.session and p.session == world.sessions.get(p.session).session.id for p in got.points)
    assert [p.cost_usd for p in costs(world, version=2).points] == [2.5, 0.5]
    assert costs(world, since="2026-11-12").points == []


def test_a_session_that_runs_is_a_point_whose_cost_is_not_whole(world):
    lead(world, 1, "2026-11-03", 1.5)
    born = world.assignments.tell(AssignmentTell(name="lead-live", text="x", birth=Birth(role="lead", owner="ticket:9")), DIRECTOR)
    assert {p.session: p.live for p in costs(world, since="").points}[born.session] is True
    assert [p.live for p in costs(world, since="").points].count(True) == 1
