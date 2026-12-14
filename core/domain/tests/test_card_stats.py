"""What a board has cost and delivered (`Cards.stats`): the cost of its cards' runs over 24 h, 7 d and for ever, the mean cost of a
finished card, the median time to deliver and the failure rate over 30 d, and the count of cards delivered, failed and under way.
Through the interface, on an in-memory ledger, the clock held still by the test."""

from typing import Any

import pytest

from debussy.board import SetCapacity, SetPause
from debussy.card import BoardLines, BoardStats, Change, NewCard, Write
from debussy.card.stats import Seen, history
from debussy.kernel.caller import Caller
from debussy.kernel.views import View
from debussy.session import LaunchTerms, SetCeilings, Start, Tell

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
        w.cards.set(str(n), Change.to_state(to))
    return n


def stats(w, now=NOW) -> BoardStats:
    w.at = now
    found: BoardStats = w.cards.reads.stats("stats")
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
    s = world.cards.reads.stats("stats")  # 48 days after: nothing ended within 30 d
    assert (s.delivery_median_s, s.failure_rate, s.delivered, s.failed) == (None, None, 1, 1)


def test_a_card_archived_before_its_end_is_in_no_count_and_one_archived_after_stays(world):
    world.define("stats", STATS)
    gone = card(world, at(10))
    kept = card(world, at(10), at(11))
    world.cards.set(str(gone), Change.archived())
    world.cards.set(str(kept), Change.archived())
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


# ---- every working board on one line (card 205, T2)

LINES = STATS.replace(
    "[[states]]",
    """[[types.journal]]
id = "question"
label = "Question au Directeur"
by = "session"

[[types.journal]]
id = "answer"
label = "Réponse du Directeur"
by = "director"
answers = "question"

[[states]]""",
    1,
).replace('"Chiffres"', '"Lignes"')
SELF = '[board]\nname = "Soi"\nself = true\n[[types]]\nid = "work"\nhandler = "card-handler"\n[[states]]\nid = "framing"\n[[states]]\nid = "done"\nend = "success"\n'
POSTE = '[board]\nmodel = "poste"\nname = "Courrier"\n'
FREE = Caller("session", "id-0099")  # a session no card owns


def lines(w, now=NOW) -> dict[str, Any]:
    w.at = now
    found: BoardLines = w.cards.reads.lines()
    return {b.board: b for b in found.boards}


def make(w, title="Une carte", board="lines") -> int:
    n: int = w.cards.create(NewCard(title=title, board=board)).id
    return n


def test_a_board_with_no_card_has_a_line_of_zeros_and_each_card_is_counted_by_what_it_is_doing(world):
    world.define("lines", LINES)
    assert lines(world)["lines"].model_dump() == {
        "board": "lines",
        "board_name": "Lignes",
        "awaiting": 0,
        "running": 0,
        "queued": 0,
        "failed": 0,
        "delivered_7d": 0,
        "paused": False,
        "problem": "",
    }
    running = make(world)  # its handler works
    asks = make(world)
    world.cards.write(str(asks), Write(kind="question", text="Une page ou deux ?"), FREE)
    failed = make(world)
    world.agent.finish(world.sessions.get(f"card-{failed}").runs[-1].id, rc=1, error=True)
    world.sessions.sweep()
    world.terms_of = lambda owner, role: LaunchTerms(at=0.7, expects=("Bash", "Read"))
    tool = make(world)  # stopped for a tool it lacks: it waits for the Director, so it is not counted failed
    world.agent.init(world.sessions.get(f"card-{tool}").runs[-1].id, mode="bypassPermissions", model="opus", tools=("Read",))
    world.sessions.sweep()
    world.boards.set_capacity("lines", SetCapacity(value=1))
    queued = make(world)
    ended = make(world)
    world.cards.set(str(ended), Change.to_state("done"))
    line = lines(world)["lines"]
    assert (line.awaiting, line.running, line.queued, line.failed) == (2, 1, 1, 1)
    assert line.awaiting == world.cards.reads.awaiting().boards["lines"].total
    assert {running, asks, failed, tool, queued, ended} and line.delivered_7d == 1


def test_a_card_is_delivered_for_seven_days_after_it_reached_a_success_state_archived_or_not(world):
    world.define("lines", LINES)
    inside, outside, failed = (make(world) for _ in range(3))
    world.at = "2026-11-13T11:00:00Z"  # 7 d 1 h before now
    world.cards.set(str(outside), Change.to_state("done"))
    world.at = "2026-11-13T13:00:00Z"  # 6 d 23 h before now
    world.cards.set(str(inside), Change.to_state("done"))
    world.cards.set(str(failed), Change.to_state("dropped"))
    world.cards.set(str(inside), Change.archived())
    assert lines(world)["lines"].delivered_7d == 1


def test_a_paused_board_says_so(world):
    world.define("lines", LINES)
    make(world)
    world.boards.set_pause("lines", SetPause(paused=True))
    assert lines(world)["lines"].paused is True


def test_the_self_board_and_a_post_s_board_have_no_line(world):
    world.define("lines", LINES)
    world.define("soi", SELF)
    world.define("courrier", POSTE)
    assert list(lines(world)) == ["lines"]


def test_a_board_whose_definition_no_longer_reads_says_why_and_counts_nothing(world):
    world.define("lines", LINES)
    make(world)
    world.outdate("lines", LINES + '[[decisions]]\nid = "go"\n')
    line = lines(world)["lines"]
    assert line.problem and (line.awaiting, line.running, line.queued, line.failed, line.delivered_7d) == (0, 0, 0, 0, 0)


def test_history_is_the_last_30_finished_cards_of_the_type_oldest_first():
    def seen(card, outcome, ended, type="work", cost=1.0):
        return Seen(outcome, "2026-11-01T00:00:00Z", ended, cost, type, card)

    cards = [
        seen(3, "success", "2026-11-03T00:00:00Z", cost=3.0),
        seen(1, "failure", "2026-11-01T12:00:00Z", cost=1.0),
        seen(2, "", "2026-11-02T00:00:00Z"),  # under way
        seen(4, "success", "2026-11-04T00:00:00Z", type="other"),
    ]
    got = history(cards, "work")
    assert [(p.card, p.value) for p in got.cost] == [(1, 1.0), (3, 3.0)]  # a failure counts for the cost
    assert [(p.card, p.value) for p in got.lead] == [(3, 172_800)]  # successes alone, seconds from birth to the end
    many = [seen(i, "success", f"2026-11-{1 + i // 24:02d}T{i % 24:02d}:00:00Z") for i in range(40)]
    assert [p.card for p in history(many, "work").cost] == list(range(10, 40))
    assert history([], "work").cost == () and history([], "work").lead == ()


CHAINED = """
[board]
name = "Chiffres"

[[types]]
id = "work"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"

[[states]]
id = "shipped"
end = "success"
from = ["done"]
"""


@pytest.mark.proves("513:C4")
def test_the_median_delivery_stops_at_the_entry_into_the_end_not_at_a_later_end_state(world):
    world.define("stats", CHAINED)
    world.at = at(10, 10)
    n = world.cards.create(NewCard(title="Une carte", board="stats")).id
    world.at = at(10, 12)
    world.cards.set(str(n), Change.to_state("done"))
    world.at = at(12, 12)  # published two days after its delivery
    world.cards.set(str(n), Change.to_state("shipped"))
    assert stats(world, at(13)).delivery_median_s == 2 * 3600
