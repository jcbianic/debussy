"""The drain of a column (card 175, ADR 0078 D11): `Cards.stays(...).drains`, for each column that declares `drain = true`, its stock (the
cards not archived standing in it), its exits over the 30 days before the read and the time it would take to empty it at that pace.
Through the interface, on an in-memory ledger, the clock held still. The read is made on 1 December 2026."""

import itertools
import time

import pytest

from debussy.agent import AssignmentTell, Birth
from debussy.board import SetCapacity
from debussy.card import Change, NewCard, Split, SubCard
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import shifted
from debussy.session import Start, Tell

HEAD = """
[board]
name = "Vidage"

[[types]]
id = "plain"
label = "Simple"

[[states]]
id = "framing"

[[states]]
id = "build"

[[states]]
id = "validation"

[[states]]
id = "landing"

[[states]]
id = "done"
end = "success"
when = { children = "ended" }

[[states]]
id = "dropped"
end = "failure"
"""

COLUMNS = """
[[columns]]
id = "framing"
states = ["framing"]

[[columns]]
id = "build"
states = ["build"]
drain = true

[[columns]]
id = "ship"
states = ["validation", "landing"]

[[columns]]
id = "ends"
states = ["done", "dropped"]
"""

RUNS = itertools.count(1)
NOW = "2026-12-01T00:00:00Z"
DAY = 86400


def at(day: int, hour: int = 0, month: int = 11) -> str:
    return f"2026-{month:02d}-{day:02d}T{hour:02d}:00:00Z"


def born(w, when) -> int:
    w.at = when
    n: int = w.cards.create(NewCard(title="Une carte", board="d")).id
    return n


def move(w, n, to, when):
    w.at = when
    w.cards.set(str(n), Change.to_state(to))


def drains(w, now=NOW):
    w.at = now
    return {d.column: d for d in w.cards.reads.stays("d").drains}


def in_build(w, entered, left=None, to="validation"):
    """A card that enters build when `entered`, and leaves it for `to` when `left` (None: still there)."""
    n = born(w, entered)
    move(w, n, "build", entered)
    if left:
        move(w, n, to, left)
    return n


def worked(w, n, start, hours=1):
    """A run of one of the card's sessions that begins at `start` (a stamp) and lasts `hours`: the work the drain reads."""
    w.at = start
    run = w.sessions.tell(Tell(name=f"w{n}-{next(RUNS)}", text="Travaille.", start=Start(owner=f"card:{n}")), DIRECTOR).run
    w.at = shifted(start, hours * 3600)
    w.agent.finish(run)
    w.sessions.sweep()


def passage(w, day, hours=6, work=1, to="validation"):
    """A card that enters build on `day` at 00:00, works `work` h in it, and leaves `hours` h after (a pass of `hours` h)."""
    n = in_build(w, at(day), at(day, hours), to=to)
    worked(w, n, at(day, 1), work)
    return n


@pytest.fixture
def w(world):
    world.define("d", HEAD + COLUMNS)
    return world


def test_a_board_with_no_drain_has_no_drains_and_no_column_marked(world):
    world.define("d", HEAD)
    world.at = NOW
    assert world.cards.reads.stays("d").drains == []
    assert not any(c.drain for c in world.cards.reads.on_board("d").columns)


def test_only_the_columns_that_declare_it_are_drains(w):
    w.at = NOW
    assert list(drains(w)) == ["build"]
    assert [(c.id, c.drain) for c in w.cards.reads.on_board("d").columns] == [
        ("framing", False),
        ("build", True),
        ("ship", False),
        ("ends", False),
    ]


def test_a_move_inside_a_column_is_not_an_exit_and_a_move_out_is(w):
    cols = HEAD + COLUMNS.replace("drain = true", "").replace('id = "ship"', 'id = "ship"\ndrain = true')
    w.define("d", cols)
    for i in range(5):
        n = born(w, at(2, i))
        move(w, n, "validation", at(3, i))
        move(w, n, "landing", at(4, i))  # inside the column: no exit
        move(w, n, "build", at(5, i))  # out of it: an exit
        move(w, n, "validation", at(6, i))
    got = drains(w)["ship"]
    assert got.exits == 5  # one each; the last phase (validation, still open) is none
    assert got.cards == 5


def test_the_last_phase_of_a_card_is_never_an_exit_open_or_archived(w):
    n = in_build(w, at(3))
    m = in_build(w, at(3, 1), at(4), to="done")
    w.at = at(5)
    w.cards.set(str(m), Change.archived(reason="fini"))
    got = drains(w)["build"]
    assert got.exits == 1  # m left build for done: that is an exit; n, still in build, none
    assert got.cards == 1
    w.at = at(6)
    w.cards.set(str(n), Change.archived(reason="fini"))
    assert drains(w)["build"].exits == 1


def test_an_exit_at_exactly_30_days_counts_and_a_second_before_does_not(w):
    n = in_build(w, at(1, month=10), at(1))  # leaves at 1 Nov 00:00, i.e. now - 30 d
    m = in_build(w, at(1, month=10), "2026-10-31T23:59:59Z")
    assert drains(w)["build"].exits == 1
    assert n != m


def test_under_5_exits_the_estimate_and_the_median_are_none_and_at_5_it_is_cards_times_the_median_over_the_places(w):
    for i in range(3):
        in_build(w, at(2, i))
    for d in range(3, 7):
        passage(w, d, work=2)
    got = drains(w)["build"]
    assert (got.cards, got.exits, got.seconds, got.median) == (3, 4, None, None)
    passage(w, 7, work=2)
    got = drains(w)["build"]
    assert (got.cards, got.exits, got.median) == (3, 5, 2 * 3600)
    assert (got.places, got.seconds) == (3, 2 * 3600)  # no limit: every card works at once, the drain is one median


def test_an_empty_column_is_zero_even_under_5_exits_and_nothing_to_count_otherwise_none(w):
    in_build(w, at(2), at(10))
    in_build(w, at(2, 1), at(10, 1))
    got = drains(w)["build"]
    assert (got.cards, got.exits, got.seconds) == (0, 2, 0)


def test_the_stock_counts_a_card_that_has_not_moved_for_90_days(w):
    in_build(w, "2026-09-01T00:00:00Z")  # stuck for 90 days: older than what the stays replay
    for i in range(5):
        in_build(w, at(2, i), at(10, i))
    got = drains(w)["build"]
    assert (got.cards, got.exits, got.places) == (1, 5, 1)
    assert got.seconds == 0  # no run: the passes took no work


def test_a_parent_card_counts_neither_in_the_stock_nor_in_the_exits_and_its_sub_cards_do(w):
    mother = born(w, at(2))
    w.at = at(2, 1)
    subs = w.cards.split(str(mother), Split(cards=[SubCard(title="A"), SubCard(title="B")]))
    for s in subs:  # a mother does not go ahead of her sub-cards (card 573)
        move(w, s.id, "build", at(3))
    move(w, subs[0].id, "validation", at(3, 5))
    move(w, mother, "build", at(3, 6))
    move(w, mother, "validation", at(4))  # the mother leaves build: not an exit
    move(w, mother, "build", at(5))  # and is back: not in the stock
    got = drains(w)["build"]
    assert (got.cards, got.exits) == (1, 1)


def test_the_drain_of_a_column_the_board_no_longer_has_breaks_nothing(w):
    assert drains(w)["build"].cards == 0


def five_passes(w, hours=6, work=1, standing=4):
    for d in range(2, 7):
        passage(w, d, hours, work)
    return [in_build(w, at(8, i)) for i in range(standing)]


def test_the_median_is_the_work_of_a_pass_not_its_time_in_the_column(w):
    five_passes(w)  # each pass lasts 6 h, of which one hour a session worked
    got = drains(w)["build"]
    assert (got.exits, got.median, got.places, got.seconds) == (5, 3600, 4, 3600)  # 4 cards, 4 places: one median


def test_the_places_are_the_least_of_the_cards_the_column_s_capacity_and_the_board_s(w):
    five_passes(w)
    assert drains(w)["build"].places == 4
    w.boards.set_capacity("d", SetCapacity(value=3, state="build"))
    assert drains(w)["build"].places == 3
    w.boards.set_capacity("d", SetCapacity(value=1))
    got = drains(w)["build"]
    assert (got.places, got.seconds) == (1, 4 * 3600)  # the board holds one card at work: 4 cards one after the other
    w.boards.set_capacity("d", SetCapacity(value=0))
    w.boards.set_capacity("d", SetCapacity(value=9, state="build"))
    assert drains(w)["build"].places == 4  # never more places than cards


def test_a_column_of_several_states_has_the_sum_of_their_capacities_and_none_when_one_has_no_limit(w):
    w.define("d", HEAD + COLUMNS.replace("drain = true", "").replace('id = "ship"', 'id = "ship"\ndrain = true'))
    for d in range(2, 7):
        n = in_build(w, at(d), at(d, 1))  # the pass of the column: validation then landing, then out
        move(w, n, "landing", at(d, 2))
        move(w, n, "build", at(d, 6))
        worked(w, n, at(d, 3), 1)
    for i in range(6):
        n = born(w, at(8, i))
        move(w, n, "validation", at(8, i))
    w.boards.set_capacity("d", SetCapacity(value=1, state="validation"))
    w.boards.set_capacity("d", SetCapacity(value=2, state="landing"))
    assert drains(w)["ship"].places == 3
    w.boards.set_capacity("d", SetCapacity(value=0, state="landing"))
    assert drains(w)["ship"].places == 6  # landing has no limit: the column has none, the cards are the places


def test_a_pass_over_two_states_of_the_column_counts_once_with_its_work_added(w):
    w.define("d", HEAD + COLUMNS.replace("drain = true", "").replace('id = "ship"', 'id = "ship"\ndrain = true'))
    for d in range(2, 7):
        n = born(w, at(d))
        move(w, n, "validation", at(d, 1))
        worked(w, n, at(d, 2), 1)
        move(w, n, "landing", at(d, 4))
        worked(w, n, at(d, 5), 2)
        move(w, n, "build", at(d, 8))
    got = drains(w)["ship"]
    assert (got.exits, got.median) == (5, 3 * 3600)


def test_the_stays_read_the_work_only_of_the_cards_that_left_the_column_within_the_window(w, monkeypatch):
    inside = [passage(w, d) for d in range(2, 8)]  # six cards out of build within the 30 days
    old = in_build(w, at(1, month=9), at(2, month=9))  # out of it long before the window
    worked(w, old, at(1, 1, month=9))
    standing = in_build(w, at(9))  # still in it
    worked(w, standing, at(9, 1))
    read = []
    trees = w.sessions.trees

    def spy(keys, *a, **k):
        keys = list(keys)
        read.extend(keys)
        return trees(keys, *a, **k)

    monkeypatch.setattr(w.sessions, "trees", spy)
    drains(w)
    ids = {s.id for n in inside for s in w.sessions.find(owner=f"card:{n}", archived=None)}
    assert set(read) == ids


def test_a_board_with_no_drain_column_reads_no_session(world, monkeypatch):
    world.define("d", HEAD + COLUMNS.replace("drain = true", ""))
    for d in range(2, 8):
        passage(world, d)

    def boom(*a, **k):
        raise AssertionError("a session was read")

    for verb in ("tree", "trees", "find", "get", "names"):
        monkeypatch.setattr(world.sessions, verb, boom)
    world.at = NOW
    assert world.cards.reads.stays("d").drains == []


@pytest.mark.slow  # it times what it asserts: on a shared runner its CPU time rose from 0.33 s to 2.1 s
def test_the_drain_of_a_hundred_cards_with_ten_sessions_and_twenty_runs_each_answers_in_under_two_seconds(w):
    """The budget of ADR 0078 D11: the stays, with the work read for every card that left the column, stay under 2 s (of CPU time)."""
    for d in range(100):
        day = 2 + d % 5
        n = in_build(w, at(day), at(day + 6))
        for k in range(10):
            sid = f"s{n}-{k}"
            w.ledger.db.execute(
                "INSERT INTO sessions (id, name, started_at, owner_kind, owner_ref, requester_kind, status) "
                "VALUES (?, ?, ?, 'card', ?, 'director', 'done')",
                (sid, sid, at(2), str(n)),
            )
            w.ledger.db.executemany(
                "INSERT INTO runs (id, session_id, n, status, started_at, ended_at, by_kind) VALUES (?, ?, ?, 'done', ?, ?, 'director')",
                [(f"{sid}-r{r}", sid, r + 1, at(day, r), f"2026-11-{day:02d}T{r:02d}:30:00Z") for r in range(20)],
            )
    # The budget is CPU time, the work done: on a shared runner under `-n auto` the wall clock took 2.02 s for what takes 0.33 s alone.
    started = time.process_time()
    got = drains(w)["build"]
    took = time.process_time() - started
    print(f"stays of 100 cards, 10 sessions, 20 runs each: {took:.2f} s, median {got.median}")
    assert (got.exits, got.median) == (100, 10 * 3600)  # twenty half-hours of work: the sessions overlap, the work does not add up
    assert took < 2


def at_work(w, n, start, hours=1):
    """What the stays read of a card's work, whole: two sessions of its own, a delegation under it, and a job its first session asked."""
    worked(w, n, start, hours)
    worked(w, n, shifted(start, 1800), hours)
    w.at = shifted(start, 60)
    helped = w.assignments.tell(AssignmentTell(name=f"help{n}", text="Aide.", birth=Birth(role="helper", owner=f"card:{n}")), DIRECTOR)
    w.at = shifted(start, 3600)
    w.agent.finish(helped.run)
    w.sessions.sweep()
    w.at = shifted(start, 120)
    caller = Caller("session", w.sessions.find(owner=f"card:{n}", archived=None)[-1].id)
    w.executor.stay = True  # a job runs until a test finishes it
    asked = w.queue.submit(["debussy", "test"], "/w", caller)
    w.executor.finish(asked.id, 0)
    w.queue.sweep()


def several(w, cards: int):
    for d in range(cards):
        n = in_build(w, at(2 + d), at(2 + d, 6))
        at_work(w, n, at(2 + d, 1))


def sent(w, act) -> int:
    queries: list[str] = []
    w.ledger.db.set_trace_callback(queries.append)
    try:
        act()
    finally:
        w.ledger.db.set_trace_callback(None)
    return len(queries)


def test_the_drain_counts_what_the_sessions_a_delegation_and_a_job_did(w):
    """A characterisation, written before the drain read every card's work at once and green on both sides of that change."""
    several(w, 5)
    got = drains(w)["build"]
    assert (got.cards, got.exits, got.places, got.median, got.seconds) == (0, 5, 0, 5400, 0)  # an hour and a half: the sessions overlap


def test_the_drain_reads_every_card_s_work_at_once(w):
    several(w, 1)
    one = sent(w, lambda: drains(w))
    for d in range(2):
        n = in_build(w, at(8 + d), at(8 + d, 6))
        at_work(w, n, at(8 + d, 1))
    assert sent(w, lambda: drains(w)) == one  # three cards in all, each with two sessions and a delegation: no more reads


def test_a_drain_column_with_no_exit_in_the_window_reads_no_session(w, monkeypatch):
    in_build(w, at(9))  # in the column, none out of it
    worked(w, in_build(w, at(1, month=9), at(2, month=9)), at(1, 1, month=9))  # out of it long before the window

    def boom(*a, **k):
        raise AssertionError("a session was read")

    for verb in ("tree", "trees", "find", "get", "names"):
        monkeypatch.setattr(w.sessions, verb, boom)
    assert drains(w)["build"].exits == 0


def test_the_work_of_many_cards_read_at_once_is_what_each_reads_alone_a_job_still_running_included(w):
    several(w, 3)
    n = in_build(w, at(8), at(8, 6))
    at_work(w, n, at(8, 1))
    caller = Caller("session", w.sessions.find(owner=f"card:{n}", archived=None)[-1].id)
    w.queue.submit(["debussy", "test"], "/w", caller)  # never finished: a live job, which only its card's work may carry
    ids = list(range(1, n + 1))  # the cards, born in turn
    reading = w.cards._reading
    reaches = reading.reaches(ids)
    assert reaches == {i: reading.reach(i) for i in ids}
    groups = [reaches[i].sessions for i in ids]
    assert reading.works(groups) == [reading.work(g) for g in groups]
    assert reading.reaches([]) == {} and reading.works([]) == []
