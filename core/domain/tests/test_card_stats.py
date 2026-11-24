"""What a board has cost and delivered (`Cards.stats`): the cost of its cards' runs over 24 h, 7 d and for ever, the mean cost of a
finished card, the median time to deliver and the failure rate over 30 d, and the count of cards delivered, failed and under way.
Through the interface, on an in-memory ledger, the clock held still by the test."""

import pytest

from debussy.card import BoardStats, NewCard
from debussy.kernel.views import View
from debussy.session import SetCeilings, Start, Tell

STATS = """
[board]
name = "Chiffres"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "done"
end = "success"

[[states]]
id = "dropped"
end = "failure"
"""

NOW = "2026-11-20T12:00:00Z"


def at(day: int, hour: int = 12) -> str:
    return f"2026-11-{day:02d}T{hour:02d}:00:00Z"


def card(w, born, ended=None, to="done", cost=0.0) -> int:
    """A card born at `born`, its handler's run (started with it) costing `cost`, moved to `to` at `ended`."""
    w.at = born
    n: int = w.cards.create(NewCard(title="Une carte", board="stats")).id
    run = w.sessions.get(f"card-{n}").runs[0].id
    w.agent.finish(run, cost=cost)
    w.sessions.sweep()
    if ended:
        w.at = ended
        w.cards.set_state(str(n), to)
    return n


def stats(w, now=NOW) -> BoardStats:
    w.at = now
    found: BoardStats = w.cards.stats("stats")
    return found


def test_a_board_with_no_card_has_nothing_to_say(world):
    world.define("stats", STATS)
    s = stats(world)
    assert (s.cost_24h_usd, s.cost_7d_usd, s.cost_usd, s.delivered, s.failed, s.running) == (0, 0, 0, 0, 0, 0)
    assert (s.budget_per_card_usd, s.delivery_median_s, s.failure_rate) == (None, None, None)


def test_the_cost_of_the_runs_is_summed_over_the_windows_the_runs_started_in(world):
    world.define("stats", STATS)
    card(world, at(1), cost=1.0)  # started 19 days before: lifetime only
    card(world, at(15), cost=2.0)  # 5 days before: 7 d and lifetime
    card(world, at(20, 6), cost=4.0)  # 6 h before: all three
    s = stats(world)
    assert (s.cost_24h_usd, s.cost_7d_usd, s.cost_usd) == (4.0, 6.0, 7.0)
    assert s.running == 3


def test_a_board_counts_its_cards_by_outcome_and_averages_what_a_finished_card_cost(world):
    world.define("stats", STATS)
    card(world, at(2), at(3), "done", cost=1.0)
    card(world, at(2), at(4), "dropped", cost=3.0)
    card(world, at(10), cost=9.0)  # under way: not in the mean
    s = stats(world)
    assert (s.delivered, s.failed, s.running) == (1, 1, 1)
    assert s.budget_per_card_usd == 2.0
    assert s.failure_rate == 0.5


def test_the_median_delivery_is_the_odd_ones_middle_and_the_even_ones_mean_creation_to_the_end_state(world):
    world.define("stats", STATS)
    card(world, at(10, 10), at(10, 12))  # 2 h
    card(world, at(11, 10), at(11, 16))  # 6 h
    card(world, at(12, 10), at(12, 11))  # 1 h, the Director's wait is part of it
    assert stats(world).delivery_median_s == 2 * 3600
    card(world, at(13, 10), at(13, 20))  # 10 h: 1, 2, 6, 10 h
    assert stats(world).delivery_median_s == 4 * 3600
    card(world, at(14, 10), at(14, 13), "dropped")  # a failure is no delivery
    assert stats(world).delivery_median_s == 4 * 3600


def test_the_delivery_and_the_failure_rate_look_at_the_last_30_days_only(world):
    world.define("stats", STATS)
    card(world, at(1), at(2), "dropped")  # ended 18 days before: inside
    card(world, at(1), at(2), "done")
    world.at = "2026-12-20T12:00:00Z"
    s = world.cards.stats("stats")  # 48 days after: nothing ended within 30 d
    assert (s.delivery_median_s, s.failure_rate, s.delivered, s.failed) == (None, None, 1, 1)


def test_a_card_archived_before_its_end_is_in_no_count_and_one_archived_after_stays(world):
    world.define("stats", STATS)
    gone = card(world, at(10))
    kept = card(world, at(10), at(11))
    world.cards.archive(str(gone))
    world.cards.archive(str(kept))
    s = stats(world)
    assert (s.delivered, s.running) == (1, 0)


def test_the_view_says_every_field_and_the_cards_of_another_board_cost_nothing_here(world):
    world.define("stats", STATS)
    world.define("other", STATS)
    world.cards.create(NewCard(title="Ailleurs", board="other"))
    assert isinstance(stats(world), View)
    assert stats(world).running == 0


def sub(w, name, owner, cost):
    """A session below `owner` (a session's name), its one run finished at `cost`."""
    told = w.sessions.tell(Tell(name=name, text="x", start=Start(owner=f"session:{owner}", cwd="/w")))
    assert told.run, told.why
    w.agent.finish(told.run, cost=cost)
    w.sessions.sweep()


def test_a_run_below_two_levels_of_sub_sessions_and_a_session_by_hand_are_each_counted_once(world):
    world.define("stats", STATS)
    n = card(world, at(10), at(11), cost=1.0)
    sub(world, "aide", f"card-{n}", 2.0)
    sub(world, "sous-aide", "aide", 4.0)
    sub(world, "sous-sous-aide", "sous-aide", 8.0)
    by_hand = world.sessions.tell(Tell(name="main", text="x", start=Start(owner=f"card:{n}", cwd="/w")))
    world.agent.finish(by_hand.run, cost=16.0)
    world.sessions.sweep()
    s = stats(world)
    assert s.cost_usd == pytest.approx(31.0)
    assert s.budget_per_card_usd == pytest.approx(31.0)


def test_the_queries_of_stats_do_not_depend_on_the_sessions_nor_on_their_depth(world):
    world.define("stats", STATS)
    world.sessions.set_ceilings(SetCeilings(cap=99))

    def queries() -> int:
        seen: list[str] = []
        world.ledger.db.set_trace_callback(seen.append)
        try:
            stats(world)
        finally:
            world.ledger.db.set_trace_callback(None)
        return len(seen)

    cards = [card(world, at(10), at(11), cost=1.0) for _ in range(3)]
    few = queries()
    for n, c in enumerate(cards):
        above = f"card-{c}"
        for d in range(5):  # a chain of five sub-sessions below each handler, and as many by hand beside it
            sub(world, f"s{n}-{d}", above, 1.0)
            above = f"s{n}-{d}"
            sub(world, f"m{n}-{d}", f"card-{c}", 1.0)
    assert queries() == few
