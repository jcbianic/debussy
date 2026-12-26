"""The stays of a board, state by state (ADR 0078, D11), `Cards.reads.stays`: each entry in a state that a move closed, counted in the window
where it ends, its net time (work and system, the Director's wait and the pause left out) and its raw time. Through the interface, on
an in-memory ledger, the clock held still by the test. The days are those of November 2026; the read is made on 1 December."""

import threading
from collections import Counter

import pytest

from debussy.card import Change, NewCard, stats
from debussy.card.timeline import Split
from debussy.kernel.caller import Caller
from debussy.kernel.clock import shifted
from debussy.kernel.errors import DomainError

HANDLER = Caller("session", "id-0001")  # the first session of the world: the handler of the first card

BOARD = """
[board]
name = "Séjours"

[[types]]
id = "plain"
label = "Simple"

[[types]]
id = "work"
handler = "card-handler"
[[types.artifacts]]
id = "framing"
label = "Le cadrage"
[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]

[[states]]
id = "framing"
label = "Cadrage"

[[states]]
id = "build"
label = "Construction"

[[states]]
id = "landing"
label = "Atterrissage"

[[states]]
id = "done"
end = "success"

[[states]]
id = "dropped"
end = "failure"
"""

NOW = "2026-12-01T00:00:00Z"


def at(day: int, hour: int = 0, minute: int = 0, month: int = 11) -> str:
    return f"2026-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}:00Z"


def later(w, now):
    """`now`, an hour and a second further for each ask already made at it in the test: `stays` says its answer again for an hour."""
    asks = vars(w).setdefault("asks", Counter())
    asks[now] += 1
    return shifted(now, (asks[now] - 1) * 3601)


def born(w, when, type="plain") -> int:
    w.at = when
    n: int = w.cards.create(NewCard(title="Une carte", board="stays", type=type)).id
    return n


def move(w, n, to, when):
    w.at = when
    w.cards.set(str(n), Change.to_state(to))


def stays(w, now=NOW):
    w.at = later(w, now)
    return {s.state: s for s in w.cards.reads.stays("stays").states}


def test_a_board_s_stays_list_every_state_that_is_not_an_end_in_the_board_s_order(world):
    world.define("stays", BOARD)
    world.at = NOW
    got = world.cards.reads.stays("stays")
    assert [s.state for s in got.states] == ["framing", "build", "landing"]
    assert [s.label for s in got.states] == ["Cadrage", "Construction", "Atterrissage"]
    assert (got.board, got.board_name) == ("stays", "Séjours")
    assert (got.since, got.until) == (at(1), NOW)  # the current window: the 30 days before the read


def test_a_state_with_no_entry_in_30_days_has_no_figure(world):
    world.define("stays", BOARD)
    n = born(world, at(10, 10))
    move(world, n, "build", at(10, 11))
    row = stays(world)["landing"]
    assert (row.entries, row.returns) == (0, 0)
    assert (row.net_median_s, row.net_p90_s, row.net_median_before_s, row.raw_median_s, row.wait_share) == (None,) * 5
    assert (row.target_s, row.over) == (None, None)


def test_a_card_that_enters_build_twice_counts_two_entries_and_one_return(world):
    world.define("stays", BOARD)
    n = born(world, at(10, 10))
    for to, h in (("build", 11), ("landing", 12), ("build", 13), ("landing", 14)):
        move(world, n, to, at(10, h))
    move(world, n, "done", at(10, 15))
    row = stays(world)["build"]
    assert (row.entries, row.returns) == (2, 1)


def test_a_return_counts_even_when_the_first_entry_is_before_the_window(world):
    world.define("stays", BOARD)
    n = born(world, at(1, 10, month=10))
    move(world, n, "build", at(1, 11, month=10))
    move(world, n, "landing", at(1, 12, month=10))
    move(world, n, "build", at(10, 11))
    move(world, n, "landing", at(10, 12))
    move(world, n, "done", at(10, 13))
    row = stays(world)["build"]
    assert (row.entries, row.returns) == (1, 1)


def test_an_entry_counts_in_the_window_where_it_ends_and_an_open_one_not_at_all(world):
    world.define("stays", BOARD)
    for start, end in ((at(30, 22), at(30, 23)), (at(31, 22, month=10), at(31, 23, month=10)), (at(1, 10, month=10), at(1, 11, month=10))):
        n = born(world, start)
        move(world, n, "build", start)
        move(world, n, "landing", end)
    born(world, at(20, 10))
    n = born(world, at(20, 10))
    move(world, n, "build", at(20, 11))
    row = stays(world)["build"]
    assert (row.entries, row.net_median_s) == (1, 3600)  # only the one that ended on 30 November
    assert row.net_median_before_s == 3600  # the one that ended on 31 October is the earlier window's


def test_the_net_stay_leaves_out_the_directors_wait_and_the_pause(world):
    world.define("stays", BOARD)
    n = born(world, at(10, 10), "work")
    move(world, n, "build", at(10, 10, 10))
    world.at = at(10, 10, 20)
    world.cards.set(str(n), Change.aside())
    world.at = at(10, 11)
    world.cards.set(str(n), Change.aside(on=False))  # 40 minutes aside
    move(world, n, "landing", at(10, 12))  # 110 minutes in build
    row = stays(world)["build"]
    assert row.raw_median_s == 110 * 60
    assert row.net_median_s == 70 * 60
    assert row.wait_share == pytest.approx(40 / 110)


def test_the_net_stay_of_a_card_is_the_one_its_gap_reads(world):
    world.define("stays", BOARD + "[targets]\nstay = { build = '1h' }\n")
    n = born(world, at(10, 10))
    move(world, n, "build", at(10, 10, 10))
    world.at = at(10, 10, 20)
    world.cards.set(str(n), Change.aside())
    world.at = at(10, 11)
    world.cards.set(str(n), Change.aside(on=False))
    world.at = at(10, 12)
    x = next(g for g in world.cards.get(str(n)).targets if g.measure == "stay")
    assert x.over  # 110 min in the state, 40 aside: 70 min, above 1 h
    move(world, n, "landing", at(10, 12))
    assert stays(world)["build"].net_median_s == x.value == 70 * 60


def test_the_net_stay_is_the_timeline_s_work_and_system(world):
    world.define("stays", BOARD)
    n = born(world, at(10, 10), "work")
    world.agent.finish(world.sessions.get(f"card-{n}").runs[0].id, cost=0.1)
    world.sessions.sweep()
    move(world, n, "build", at(10, 11))
    move(world, n, "landing", at(10, 13))
    phase = next(p for p in world.cards.trace.timeline(str(n)).phases if p.state == "build")
    assert stays(world)["build"].net_median_s == phase.split.work_s + phase.split.system_s


def test_the_net_is_work_plus_system():
    assert Split(work=5, wait=7, system=11).net == 16


def test_the_median_of_the_30_days_before_reads_the_entries_that_ended_then(world):
    world.define("stays", BOARD)
    for day, minutes in ((5, 30), (6, 90)):  # last month: 30 and 90 minutes, the median is 60
        n = born(world, at(day, 10, month=10))
        move(world, n, "build", at(day, 10, month=10))
        move(world, n, "landing", at(day, 10 + minutes // 60, minutes % 60, month=10))
    n = born(world, at(20, 10))
    move(world, n, "build", at(20, 10))
    move(world, n, "landing", at(20, 12))
    row = stays(world, at(1, 0, month=12))["build"]
    assert (row.net_median_s, row.net_median_before_s) == (7200, 3600)


def test_the_p90_is_the_nearest_rank(world):
    world.define("stays", BOARD)
    for i in range(1, 11):  # ten entries of 1 to 10 hours: rank ceil(0.9 x 10) = 9, the ninth
        n = born(world, at(i, 0))
        move(world, n, "build", at(i, 0))
        move(world, n, "landing", at(i, i))
    row = stays(world)["build"]
    assert (row.entries, row.net_p90_s, row.net_median_s) == (10, 9 * 3600, round(5.5 * 3600))


def test_the_directors_share_is_the_sum_of_waits_over_the_raw_time(world):
    world.define("stays", BOARD)
    for day, aside in ((10, 30), (11, 0)):  # 60 minutes in build each; the first 30 of them aside
        n = born(world, at(day, 9))
        move(world, n, "build", at(day, 10))
        if aside:
            world.at = at(day, 10, 10)
            world.cards.set(str(n), Change.aside())
            world.at = at(day, 10, 10 + aside)
            world.cards.set(str(n), Change.aside(on=False))
        move(world, n, "landing", at(day, 11))
    row = stays(world)["build"]
    assert row.wait_share == pytest.approx(30 / 120)


def test_a_state_renamed_or_removed_from_the_board_gives_no_row_and_breaks_nothing(world):
    world.define("stays", BOARD)
    n = born(world, at(10, 9))
    move(world, n, "build", at(10, 10))
    move(world, n, "landing", at(10, 11))
    world.outdate("stays", BOARD.replace('id = "build"', 'id = "make"').replace('label = "Construction"', 'label = "Faire"'))
    got = world.cards.reads.stays("stays")
    assert [s.state for s in got.states] == ["framing", "make", "landing"]
    assert next(s for s in got.states if s.state == "make").entries == 0  # the old `build` has no row; the new one no entry


def test_with_a_stay_target_the_entries_above_it_are_counted(world):
    world.define("stays", BOARD + "[targets]\nstay = { build = '30m' }\n")
    for day, minutes in ((10, 20), (11, 40), (12, 90)):
        n = born(world, at(day, 9))
        move(world, n, "build", at(day, 10))
        move(world, n, "landing", at(day, 10 + minutes // 60, minutes % 60))
    row = stays(world)["build"]
    assert (row.target_s, row.over, row.entries) == (1800, 2, 3)  # 40 and 90 minutes are above 30; 20 is not


def test_without_a_target_target_and_over_are_none(world):
    world.define("stays", BOARD)
    n = born(world, at(10, 9))
    move(world, n, "build", at(10, 10))
    move(world, n, "landing", at(10, 11))
    row = stays(world)["build"]
    assert (row.target_s, row.over) == (None, None)


def test_a_target_with_no_entry_has_no_over(world):
    world.define("stays", BOARD + "[targets]\nstay = { landing = '30m' }\n")
    row = stays(world)["landing"]
    assert (row.target_s, row.over) == (1800, None)


def test_an_unknown_board_is_not_found(world):
    with pytest.raises(DomainError) as e:
        world.cards.reads.stays("ghost")
    assert e.value.kind == "not_found"


def test_stays_reads_no_session_without_a_drain_column(world, monkeypatch):
    world.define("stays", BOARD)
    n = born(world, at(10, 9), "work")
    move(world, n, "build", at(10, 10))
    move(world, n, "landing", at(10, 11))

    def boom(*a, **k):
        raise AssertionError("a session was read")

    for verb in ("tree", "find", "get", "names"):
        monkeypatch.setattr(world.sessions, verb, boom)
    assert stays(world)["build"].entries == 1


def test_a_card_archived_in_an_end_state_counts_its_closed_entries(world):
    world.define("stays", BOARD)
    n = born(world, at(10, 9))
    move(world, n, "build", at(10, 10))
    move(world, n, "done", at(10, 11))
    world.at = at(10, 12)
    world.cards.set(str(n), Change.archived(reason="fini"))
    assert stays(world)["build"].entries == 1


def test_the_stays_read_every_card_s_journal_at_once(world):
    world.define("stays", BOARD)

    def reads(cards: int) -> int:
        for i in range(cards):
            n = born(world, at(10, 10 + i), "work")
            move(world, n, "build", at(10, 12 + i))
        sent: list[str] = []
        world.ledger.db.set_trace_callback(sent.append)
        try:
            stays(world)
        finally:
            world.ledger.db.set_trace_callback(None)
        return len(sent)

    one = reads(1)
    assert reads(3) == one  # four cards in all: the count does not grow with them


def _two_windows(world, before_s: int, now_s: int, extra: str = ""):
    """One entry in build ending last month (`before_s` of net time) and one ending this month (`now_s`)."""
    world.define("stays", BOARD + extra)
    for month, day, secs in ((10, 5, before_s), (11, 10, now_s)):
        n = born(world, at(day, 9, month=month))
        move(world, n, "build", at(day, 10, month=month))
        move(world, n, "landing", f"2026-{month:02d}-{day:02d}T{10 + secs // 3600:02d}:{secs % 3600 // 60:02d}:{secs % 60:02d}Z")
    return stays(world)["build"]


@pytest.mark.parametrize(
    ("before", "now", "net", "change"),
    [
        (3600, 3600 + 29, 29, "same"),
        (3600, 3600 - 29, -29, "same"),
        (3600, 3600 + 30, 30, "up"),
        (3600, 3600 - 30, -30, "down"),
        (3600, 3600, 0, "same"),
    ],
)
def test_the_change_to_the_30_days_before_is_same_under_30_seconds_else_up_or_down(world, before, now, net, change):
    row = _two_windows(world, before, now)
    assert (row.net_change_s, row.change) == (net, change)


def test_without_a_median_of_the_30_days_before_there_is_no_change(world):
    world.define("stays", BOARD)
    n = born(world, at(10, 9))
    move(world, n, "build", at(10, 10))
    move(world, n, "landing", at(10, 11))
    row = stays(world)["build"]
    assert (row.net_change_s, row.change) == (None, None)


def test_the_p90_is_over_when_the_state_s_target_gap_says_so(world):
    row = _two_windows(world, 3600, 7200, "[targets]\nstay = { build = '1h' }\n")
    assert row.p90_over is True


def test_the_p90_is_not_over_under_its_target_or_when_met_exactly(world):
    assert _two_windows(world, 3600, 3600, "[targets]\nstay = { build = '1h' }\n").p90_over is False


def test_without_a_target_or_an_entry_p90_over_is_none(world):
    assert _two_windows(world, 3600, 7200).p90_over is None
    world.define("stays", BOARD + "[targets]\nstay = { landing = '30m' }\n")
    assert stays(world)["landing"].p90_over is None


@pytest.mark.proves("638:C7")
def test_the_stays_are_said_again_for_an_hour_then_computed_anew(world):
    world.define("stays", BOARD)
    world.define("other", BOARD)
    n = born(world, at(10, 9))
    move(world, n, "build", at(10, 10))
    world.at = NOW
    first = world.cards.reads.stays("stays")
    move(world, n, "landing", NOW)  # a card leaves a state between two asks
    world.at = "2026-12-01T00:59:59Z"
    assert world.cards.reads.stays("stays") == first
    assert world.cards.reads.stays("other").until == "2026-12-01T00:59:59Z"  # another board has its own answer
    world.at = "2026-12-01T01:00:00Z"
    again = world.cards.reads.stays("stays")
    assert again.until == "2026-12-01T01:00:00Z"
    assert next(s for s in again.states if s.state == "build").entries == 1


@pytest.mark.slow  # it waits on real time: the second thread is given 0.5 s to compute
@pytest.mark.proves("638:C7")
def test_two_asks_for_a_board_at_once_make_one_computation(world, monkeypatch):
    world.define("stays", BOARD)
    world.at = NOW
    computed: list[int] = []
    computing, go = threading.Event(), threading.Event()
    rows = stats.stays

    def counted(*args, **kwargs):
        computed.append(1)
        computing.set()
        go.wait(10)
        return rows(*args, **kwargs)

    monkeypatch.setattr(stats, "stays", counted)
    said: list[object] = []
    first, second = (threading.Thread(target=lambda: said.append(world.cards.reads.stays("stays"))) for _ in range(2))
    first.start()
    assert computing.wait(10)
    second.start()
    second.join(0.5)  # without one computation for both, it computes and answers while the first is held
    go.set()
    first.join(10)
    second.join(10)
    assert len(computed) == 1 and said[0] == said[1]
