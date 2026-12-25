"""A card read against its board's targets (ADR 0078), `Cards.get` and `Cards.stats`: the cost, the lead and the stay of a card beside
the target each has, the gap of those that have one; and, by type, a board's medians beside its targets. Through the interface, on
an in-memory ledger, the clock held still by the test. The lead and the stay of a card under way are read at the moment of the read."""

import pytest

from debussy.card import Change, NewCard, Split, SubCard
from debussy.cycle import USUAL_MIN, Targets, Usual
from debussy.kernel.caller import Caller
from debussy.queue import SetQueueCeilings

BOARD = """
[board]
name = "Écarts"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[types]]
id = "plain"
label = "Simple"

[[states]]
id = "framing"
label = "Cadrage"

[[states]]
id = "build"
label = "Construction"

[[states]]
id = "done"
end = "success"
when = { children = "ended" }

[[states]]
id = "dropped"
end = "failure"
"""

CHAINED = BOARD.replace(
    '[[states]]\nid = "dropped"',
    '[[states]]\nid = "published"\nend = "success"\nfrom = ["done"]\n\n[[states]]\nid = "dropped"',
)

TARGETS = """
[targets]
cost = { work = 2.0 }
lead = { work = "1h" }
stay = { build = "15m" }
"""


def at(hour: int, minute: int = 0) -> str:
    return f"2026-11-20T{hour:02d}:{minute:02d}:00Z"


def born(w, when, *, type="work", cost=0.0) -> int:
    """A card born at `when`, its handler's run (if its type has one) costing `cost`."""
    w.at = when
    n: int = w.cards.create(NewCard(title="Une carte", board="gaps", type=type)).id
    if type == "work":
        w.agent.finish(w.sessions.get(f"card-{n}").runs[0].id, cost=cost)
        w.sessions.sweep()
    return n


def gaps(w, n, now):
    w.at = now
    return {(g.measure, g.state): g for g in w.cards.get(str(n)).targets}


def test_a_card_shows_each_target_that_applies_with_its_value(world):
    world.define("gaps", BOARD + TARGETS)
    n = born(world, at(10), cost=3.0)
    world.at = at(10, 10)
    world.cards.set(str(n), Change.to_state("build"))
    got = gaps(world, n, at(11, 30))
    assert list(got) == [("cost", ""), ("lead", ""), ("stay", "build")]
    cost, lead, stay = got.values()
    assert (cost.value, cost.target, cost.over, cost.delta) == (3.0, 2.0, True, 1.0)
    assert (lead.value, lead.target, lead.over, lead.delta) == (5400, 3600, True, 1800)
    assert (stay.value, stay.target, stay.state_label, stay.over) == (4800, 900, "Construction", True)


def test_a_card_under_its_targets_says_so(world):
    world.define("gaps", BOARD + TARGETS)
    n = born(world, at(10), cost=1.0)
    got = gaps(world, n, at(10, 5))
    assert [(g.value, g.over, g.delta) for g in got.values()][:2] == [(1.0, False, 0), (300, False, 0)]
    assert ("stay", "build") not in got


def test_the_stay_is_the_time_in_the_state_less_the_directors_wait_and_the_pause(world):
    world.define("gaps", BOARD + "[targets]\nstay = { build = '1h' }\n")
    n = born(world, at(10))
    world.at = at(10, 10)
    world.cards.set(str(n), Change.to_state("build"))
    world.at = at(10, 20)
    world.cards.set(str(n), Change.aside())
    world.at = at(11)
    world.cards.set(str(n), Change.aside(on=False))
    stay = gaps(world, n, at(11, 30))[("stay", "build")]
    assert (stay.value, stay.over) == (40 * 60, False)  # 80 min in the state, 40 of them put aside: the card is not late
    stay = gaps(world, n, at(12, 30))[("stay", "build")]
    assert (stay.value, stay.over) == (100 * 60, True)


def test_the_stay_does_not_move_a_second_with_five_parts(world):
    """A characterisation, written before the timeline had five parts and green on both sides of the change: the stay is the time in
    the state less the Director's wait (ADR 0078, D2), whatever the rest of the time is made of."""
    world.define("gaps", BOARD + "[targets]\nstay = { build = '15m' }\n")
    world.executor.stay = True  # a job runs until a test finishes it
    world.queue.set_ceilings(SetQueueCeilings(cap=1))
    world.at = at(10)
    n = world.cards.create(NewCard(title="Une carte", board="gaps", type="work")).id
    world.cards.set(str(n), Change.to_state("build"))
    handler = Caller("session", world.sessions.get(f"card-{n}").session.id)
    world.at = at(10, 10)
    world.queue.submit(["debussy", "test"], "/w", handler)  # in the foreground: the handler waits on it, from 10:10
    world.at = at(10, 20)
    world.queue.submit(["debussy", "run", "slow"], "/w", handler, detached=True)  # waits in line behind the first (a cap of one)
    world.at = at(10, 30)
    world.cards.set(str(n), Change.aside())  # the Director's wait: 10:30 to 11:00
    world.at = at(11)
    world.cards.set(str(n), Change.aside(on=False))
    stay = gaps(world, n, at(12))[("stay", "build")]
    assert stay.value == (120 - 30) * 60  # 2 h in the state, 30 min of them the Director's: whatever ran, queued or idled
    assert stay.over is True


def test_the_stay_of_a_card_not_over_its_target_reads_no_timeline_and_is_the_raw_time(world):
    world.define("gaps", BOARD + "[targets]\nstay = { build = '1h' }\n")
    n = born(world, at(10))
    world.at = at(10, 10)
    world.cards.set(str(n), Change.to_state("build"))
    stay = gaps(world, n, at(10, 40))[("stay", "build")]
    assert (stay.value, stay.over) == (30 * 60, False)


def test_a_finished_card_s_lead_is_frozen_at_its_success(world):
    world.define("gaps", BOARD + TARGETS)
    n = born(world, at(10), cost=1.0)
    world.at = at(10, 40)
    world.cards.set(str(n), Change.to_state("done"))
    first = gaps(world, n, at(11))
    later = gaps(world, n, at(15))
    assert first[("lead", "")].value == later[("lead", "")].value == 2400
    assert ("stay", "build") not in later


def test_a_card_that_failed_has_a_cost_and_no_lead(world):
    world.define("gaps", BOARD + TARGETS)
    n = born(world, at(10), cost=5.0)
    world.at = at(10, 20)
    world.cards.set(str(n), Change.to_state("dropped"))
    got = gaps(world, n, at(12))
    assert [(g.measure, g.over) for g in got.values()] == [("cost", True)]


def test_a_card_on_a_board_without_targets_shows_none(world):
    world.define("gaps", BOARD)
    n = born(world, at(10), cost=9.0)
    assert gaps(world, n, at(12)) == {}


def test_a_type_with_no_target_shows_none(world):
    world.define("gaps", BOARD + TARGETS)
    n = born(world, at(10), type="plain")
    assert gaps(world, n, at(12)) == {}


def test_a_parent_card_s_cost_is_read_against_its_target_with_its_sub_cards(world):
    world.define("gaps", BOARD + TARGETS)
    n = born(world, at(10), cost=1.5)
    world.cards.split(str(n), Split(cards=[SubCard(title=t) for t in ("A", "B")]))
    kid = world.cards.get(str(n)).split.cards[0].id
    world.agent.finish(world.sessions.get(f"card-{kid}").runs[0].id, cost=1.0)
    world.sessions.sweep()
    assert gaps(world, n, at(11))[("cost", "")].value == 2.5


def test_the_board_s_stats_give_each_type_its_medians_beside_its_targets(world):
    world.define("gaps", BOARD + TARGETS)
    for hour, cost, to in ((10, 1.0, "done"), (11, 5.0, "done"), (12, 9.0, "dropped")):
        n = born(world, at(hour), cost=cost)
        world.at = at(hour, 20 + hour - 10)
        world.cards.set(str(n), Change.to_state(to))
    born(world, at(13), cost=40.0)
    world.at = at(14)
    by = world.cards.reads.stats("gaps").by_type
    row = by[0]
    assert (row.type, row.label, row.cards) == ("work", "Travail", 3)
    assert (row.cost.median, row.cost.high) == (5.0, 2.0)
    assert (row.lead.median, row.lead.high) == (1230, 3600)  # successes alone: 20 and 21 min, the mean of the two


def test_a_type_that_delivered_nothing_has_a_cost_median_and_no_lead_median(world):
    world.define("gaps", BOARD + TARGETS)
    n = born(world, at(10), cost=3.0)
    world.at = at(10, 30)
    world.cards.set(str(n), Change.to_state("dropped"))
    row = world.cards.reads.stats("gaps").by_type[0]
    assert (row.cost.median, row.lead.median, row.lead.high) == (3.0, None, 3600)


def finish(w, n, when, to="done"):
    w.at = when
    w.cards.set(str(n), Change.to_state(to))


def figures(w, type="work"):
    return next(r for r in w.cards.reads.stats("gaps").by_type if r.type == type)


def test_every_type_is_listed_in_the_board_s_order_a_type_without_a_finished_card_draws_nothing(world):
    world.define("gaps", BOARD + TARGETS)
    born(world, at(10), type="plain")
    world.at = at(12)
    by = world.cards.reads.stats("gaps").by_type
    assert [r.type for r in by] == ["work", "plain"]
    for r in by:
        assert r.cards == 0
        assert (r.cost.median, r.cost.points, r.lead.median, r.lead.points) == (None, [], None, [])


def test_the_cost_history_counts_successes_and_failures_the_lead_history_successes_alone(world):
    world.define("gaps", BOARD + TARGETS)
    ids = [born(world, at(10 + i), cost=c) for i, c in enumerate((1.0, 5.0, 9.0))]
    for i, (n, to) in enumerate(zip(ids, ("done", "dropped", "done"), strict=True)):
        finish(world, n, at(10 + i, 30), to)
    born(world, at(13), cost=40.0)
    world.at = at(14)
    row = figures(world)
    assert [(p.card, p.value) for p in row.cost.points] == [(ids[0], 1.0), (ids[1], 5.0), (ids[2], 9.0)]
    assert [(p.card, p.value) for p in row.lead.points] == [(ids[0], 1800), (ids[2], 1800)]


def test_a_point_says_its_card_s_title_and_an_archived_card_weighs_without_being_drawn(world):
    world.define("gaps", BOARD + TARGETS)
    ids = [born(world, at(10 + i), cost=c) for i, c in enumerate((1.0, 5.0, 9.0))]
    for i, n in enumerate(ids):
        finish(world, n, at(10 + i, 30))
    world.cards.set(str(ids[0]), Change.titled("Corriger le pied de page"))
    world.cards.set(str(ids[2]), Change.archived())
    cost = figures(world).cost
    assert [(p.card, p.latest) for p in cost.points] == [(ids[0], False), (ids[1], True)]
    assert cost.points[0].title == "Corriger le pied de page"
    assert (cost.median, cost.count) == (5.0, 3)  # the archived one is still in the history


def test_the_history_keeps_the_last_30_finished_cards_oldest_first(world):
    world.define("gaps", BOARD + TARGETS)
    ids = []
    for i in range(31):
        ids.append(born(world, at(10), cost=float(i + 1)))
        finish(world, ids[-1], at(11, i))
    world.at = at(13)
    row = figures(world)
    assert [p.card for p in row.cost.points] == ids[1:]
    assert [p.value for p in row.cost.points] == [float(i) for i in range(2, 32)]
    assert len(row.lead.points) == 30


def test_a_card_finished_40_days_ago_counts_if_it_is_among_the_last_30(world):
    world.define("gaps", BOARD + TARGETS)
    n = born(world, at(10), cost=3.0)
    finish(world, n, at(11))
    world.at = "2026-12-30T12:00:00Z"
    row = figures(world)
    assert (row.cards, row.cost.median, row.lead.median) == (1, 3.0, 3600)
    assert [p.card for p in row.cost.points] == [n]


def test_the_median_is_the_mean_of_the_middle_two_of_an_even_count_and_the_middle_of_an_odd_one(world):
    world.define("gaps", BOARD + TARGETS)
    for hour, cost in ((10, 1.0), (11, 5.0)):
        finish(world, born(world, at(hour), cost=cost), at(hour, 30))
    world.at = at(13)
    assert figures(world).cost.median == 3.0
    finish(world, born(world, at(12), cost=9.0), at(12, 30))
    world.at = at(14)
    assert figures(world).cost.median == 5.0


def test_a_fixed_target_is_the_range_and_each_point_has_its_side(world):
    world.define("gaps", BOARD + TARGETS)
    for hour, cost, minutes in ((10, 1.0, 20), (11, 2.0, 60), (12, 5.0, 120)):
        finish(world, born(world, at(hour), cost=cost), at(hour + minutes // 60, minutes % 60))
    world.at = at(20)
    row = figures(world)
    assert (row.cost.kind, row.cost.low, row.cost.high, row.cost.n) == ("target", None, 2.0, 0)
    assert [p.side for p in row.cost.points] == ["below", "below", "above"]
    assert [p.out for p in row.cost.points] == [
        False,
        False,
        True,
    ]  # the brick says « out » itself: `below` is also a point within the target
    assert (row.lead.kind, row.lead.low, row.lead.high, row.lead.n) == ("target", None, 3600, 0)
    assert [p.side for p in row.lead.points] == ["below", "below", "above"]


def test_a_figure_without_a_target_has_no_range_and_no_side(world):
    world.define("gaps", BOARD)
    finish(world, born(world, at(10), cost=3.0), at(11))
    world.at = at(12)
    row = figures(world)
    for fig in (row.cost, row.lead):
        assert (fig.kind, fig.low, fig.high, fig.n) == ("", None, None, 0)
        assert [p.side for p in fig.points] == [""]
    assert row.cost.median == 3.0


def test_a_board_without_targets_lists_its_types_all_the_same(world):
    world.define("gaps", BOARD)
    assert [r.type for r in world.cards.reads.stats("gaps").by_type] == ["work", "plain"]


def test_a_usual_range_changes_no_gap_and_leaves_the_pass_silent(world):
    """A range is not a target (ADR 0072, D9): a board that learns a range reads the same gaps as one that tracks nothing."""
    world.define("gaps", BOARD + TARGETS + '[targets.usual]\nlines = { side = "high" }\n')
    n = born(world, at(10), cost=3.0)
    tracked = gaps(world, n, at(11, 30))
    world.define("gaps", BOARD + TARGETS)
    assert {k: (g.value, g.target, g.over) for k, g in tracked.items()} == {
        k: (g.value, g.target, g.over) for k, g in gaps(world, n, at(11, 30)).items()
    }
    world.define("gaps", BOARD + '[targets.usual]\nlines = { side = "high" }\n')
    assert gaps(world, n, at(11, 30)) == {}  # alone, a tracked figure asks nothing of the card nor of the pass


def test_a_gap_of_a_card_carries_the_whole_contract_of_a_figure_read_against_its_range(world):
    world.define("gaps", BOARD + TARGETS)
    n = born(world, at(10), cost=3.0)
    world.at = at(10, 10)
    world.cards.set(str(n), Change.to_state("build"))
    got = gaps(world, n, at(11, 30))
    for g in got.values():
        assert (g.kind, g.source, g.low, g.n, g.side, g.status, g.out) == ("target", "target", None, 0, "high", "out", True)
        assert (g.high, g.delta) == (g.target, g.value - g.target)
    calm = gaps(world, born(world, at(12), cost=1.0), at(12, 5))
    assert [(g.status, g.out, g.delta) for g in calm.values()][:2] == [("within", False, 0), ("within", False, 0)]


USUAL_COST = '\n[targets.usual]\ncost = { side = "high" }\nlead = { side = "low" }\n'
COSTS = [1.0, 1.1, 0.9, 1.0, 1.2, 0.8, 1.0, 1.1, 50.0]  # oldest first; the last is the one that is far out


def finish_all(w, costs, to="done"):
    """One card of `work` ended per cost, an hour apart, the first the oldest; the clock stays after the last."""
    for i, cost in enumerate(costs):
        finish(w, born(w, at(1 + i), cost=cost), at(1 + i, 30), to)
    w.at = at(20)


def learned(costs, name="cost"):
    """What Cycle itself learns from `costs` (oldest first), asked directly: the reference the stats page must equal."""
    return Targets(usual=(Usual(name, "high"),)).learn({name: list(reversed(costs))})[name]


def test_a_tracked_cost_is_read_against_the_range_cycle_learns_from_the_same_history(world):
    world.define("gaps", BOARD + USUAL_COST)
    finish_all(world, COSTS)
    fig = figures(world).cost
    want = learned(COSTS)
    assert (fig.kind, fig.low, fig.high, fig.n) == ("usual", want.low, want.high, want.n)
    assert fig.n == 9 and fig.high is not None
    assert [p.value for p in fig.points] == COSTS  # the history is st.history's: oldest first


def test_a_tracked_cost_under_eight_values_has_no_bounds_and_says_how_many_it_has(world):
    world.define("gaps", BOARD + USUAL_COST)
    finish_all(world, COSTS[:5])
    fig = figures(world).cost
    assert (fig.kind, fig.low, fig.high, fig.n) == ("usual", None, None, 5)
    assert [p.side for p in fig.points] == [""] * 5


def test_a_tracked_lead_is_learned_from_the_successes_alone(world):
    world.define("gaps", BOARD + USUAL_COST)
    finish_all(world, COSTS[:8])
    finish(world, born(world, at(12), cost=1.0), at(12, 40), "dropped")  # a failure: in the cost's history, not the lead's
    fig = figures(world)
    assert (fig.cost.n, fig.lead.n) == (9, 8)


def test_a_fixed_target_wins_over_the_range_a_tracked_figure_would_learn(world):
    world.define("gaps", BOARD + TARGETS + USUAL_COST)
    finish_all(world, COSTS)
    fig = figures(world).cost
    assert (fig.kind, fig.low, fig.high, fig.n) == ("target", None, 2.0, 0)


def test_the_range_the_stats_give_a_type_is_the_one_a_card_under_way_of_that_type_is_read_against(world):
    world.define("gaps", BOARD + TARGETS + USUAL_COST)
    finish_all(world, COSTS)
    n = born(world, at(21), cost=3.0)
    world.at = at(21, 30)
    fig = figures(world).cost
    cost = gaps(world, n, at(21, 30))[("cost", "")]
    assert (cost.kind, cost.low, cost.high, cost.n) == (fig.kind, fig.low, fig.high, fig.n) == ("target", None, 2.0, 0)
    assert cost.status == "out" and cost.value > fig.high  # the page of the card and the stats say the same bound, the card out of it


def test_a_range_only_learned_is_on_the_stats_but_a_card_has_no_cost_gap_for_it(world):
    """What the GapView lacks (ADR 0072, D9): a learned range gives a card no Gap, so the type's range can be compared only to `Targets.learn`."""
    world.define("gaps", BOARD + USUAL_COST)
    finish_all(world, COSTS)
    n = born(world, at(21), cost=3.0)
    fig = figures(world).cost
    want = learned(COSTS)
    assert (fig.low, fig.high, fig.n) == (want.low, want.high, want.n) and fig.high is not None
    assert ("cost", "") not in gaps(world, n, at(21, 30))


def test_a_point_has_a_side_only_beyond_a_bound_on_the_side_the_board_watches(world):
    world.define("gaps", BOARD + USUAL_COST)
    finish_all(world, [*COSTS[:8], 0.001])
    assert [p.side for p in figures(world).cost.points] == [""] * 9  # the board watches the cost's high side: a low one is nothing
    world.define("gaps", BOARD + '\n[targets.usual]\ncost = { side = "both" }\n')
    assert figures(world).cost.points[-1].side == "below"
    assert [p.out for p in figures(world).cost.points] == [False] * 8 + [True]


def test_a_point_far_above_the_range_is_above_and_the_ones_inside_have_no_side(world):
    world.define("gaps", BOARD + USUAL_COST)
    finish_all(world, COSTS)
    assert [p.side for p in figures(world).cost.points] == [""] * 8 + ["above"]
    assert [p.out for p in figures(world).cost.points] == [False] * 8 + [True]


def test_a_cost_or_a_lead_the_board_does_not_track_stays_without_a_range(world):
    world.define("gaps", BOARD)
    finish_all(world, COSTS)
    fig = figures(world).cost
    assert (fig.kind, fig.low, fig.high, fig.n, fig.median) == ("", None, None, 0, 1.0)
    assert [p.side for p in fig.points] == [""] * 9


def test_a_type_figure_says_it_is_short_how_many_values_a_range_asks_and_which_point_is_the_latest(world):
    world.define("gaps", BOARD + USUAL_COST)
    finish_all(world, COSTS[:5])
    fig = figures(world).cost
    assert (fig.short, fig.need, fig.count) == (True, USUAL_MIN, 5)
    assert [p.latest for p in fig.points] == [False, False, False, False, True]
    world.define("gaps", BOARD + TARGETS)
    assert figures(world).cost.short is False  # a target is a bound: never short
    world.define("gaps", BOARD)
    assert figures(world).cost.short is False


def _published(world):
    """A card of a board that chains two ends: delivered at 10:40, published at 15:00."""
    world.define("gaps", CHAINED + TARGETS)
    n = born(world, at(10), cost=1.0)
    world.at = at(10, 40)
    world.cards.set(str(n), Change.to_state("done"))
    world.at = at(15)
    world.cards.set(str(n), Change.to_state("published"))
    return n


@pytest.mark.proves("513:C4")
def test_a_published_card_s_lead_is_frozen_at_its_delivery(world):
    n = _published(world)
    assert gaps(world, n, at(18))[("lead", "")].value == 2400


@pytest.mark.proves("513:C4")
def test_the_lead_history_of_a_type_stops_at_the_delivery_of_its_published_cards(world):
    n = _published(world)
    world.at = at(18)
    assert [(p.card, p.value) for p in figures(world).lead.points] == [(n, 2400)]


def test_the_board_list_reads_the_state_lines_of_its_delivered_cards_at_once(world, monkeypatch):
    """A list or a tile counts the figures out of range of each card: the lead of a delivered one stops at its entry into the end, read
    from its journal; those lines come in one read whatever the number of delivered cards."""
    from debussy.journal import Journal

    world.define("gaps", BOARD + TARGETS)
    calls: list[list[str]] = []
    real = Journal.of_each

    def spy(self, owners, kinds=None, actor=None):
        if kinds and "state" in kinds:
            calls.append(list(owners))
        return real(self, owners, kinds, actor)

    monkeypatch.setattr(Journal, "of_each", spy)

    def deliver(minute):
        n = born(world, at(10, minute))
        world.at = at(10, minute + 20)
        world.cards.set(str(n), Change.to_state("done"))

    def reads():
        calls.clear()
        world.cards.reads.on_board("gaps")
        return len(calls)

    deliver(0)
    few = reads()
    for m in (1, 2, 3, 4):
        deliver(m)
    assert reads() == few


def test_the_figures_of_a_board_are_read_on_as_many_statements_for_six_cards_as_for_two(world):
    """The tiles of a board, a page of its list (which counts the figures of the whole list) and the Board Steward's signals say the figures
    of every card at once: the stay of a card over its target is read from its whole journal, all of them in one read."""

    def statements(n: int) -> list[int]:
        w = type(world)()
        w.define("gaps", BOARD + TARGETS + "[targets.usual]\nlines = { side = 'high' }\n")
        for c in [born(w, at(10, i)) for i in range(n)]:
            w.cards.set(str(c), Change.to_state("build"))
        w.at = at(12)
        with w.ledger.metered() as board:
            tiles = [p.out for col in w.cards.reads.on_board("gaps").columns for s in col.states for p in s.cards]
        with w.ledger.metered() as page:
            listed = w.cards.list(limit=1, activity=True).out
        with w.ledger.metered() as signals:
            told = [g.card for g in w.cards.reads.signals("gaps", gaps=True).gaps if g.over]
        assert (tiles, listed, len(told)) == ([["lead", "stay"]] * n, n, 2 * n)
        took = [int(m.statements) for m in (board, page, signals)]
        w.close()
        return took

    # the whole journal and the deposits of each card were read one by one, whether it was over its target or not
    assert statements(2) == statements(6)
