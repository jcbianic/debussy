"""A measure against its reference and the hot spots (ADR 0072): at the writing, in its transaction, the card's measure is compared with the
last measure of the last card of its board that ended in success (the card measured left out), and the files most touched by the last 50 such
cards are weighed. What is computed is kept in the line, frozen: it says `next` as it was then. Through the interface, on an in-memory
ledger and a real repository."""

import functools
import json
import subprocess
from typing import Literal

import pytest

from conftest import tree_of
from debussy.card import Change, Measure, NewCard
from debussy.card import journal as j
from debussy.cycle import USUAL_MIN
from debussy.journal import Entry, Journal

BOARD = """
[board]
name = "Reference"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"

[[states]]
id = "dropped"
end = "failure"
"""

IDENT = ["-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false"]
SIZES = {"a": 10, "b": 8, "c": 6, "d": 5, "e": 4, "f": 3, "g": 2}


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *IDENT, *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    """A clone of `main` holding seven source files `src/a.py`…`src/g.py` of the sizes of SIZES, and an `old.py`."""
    origin, clone = tmp_path / "origin", tmp_path / "clone"
    subprocess.run(["git", "init", "-q", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "clone", "-q", str(origin), str(clone)], check=True, capture_output=True)
    (clone / "src").mkdir()
    for name, n in {**SIZES, "old": 4, "hot": 4}.items():
        (clone / "src" / f"{name}.py").write_text("x\n" * n)
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "base")
    git(clone, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(clone, "remote", "set-head", "origin", "main")
    return clone


@pytest.fixture
def board(world):
    world.define("reference", BOARD)
    return world


def card(w, title="Une") -> str:
    return str(w.cards.create(NewCard(title=title, board="reference")).id)


def touch(repo, *names):
    """The card's work: a line more in each of these files, the others as the base has them."""
    git(repo, "checkout", "--", ".")
    for n in names:
        with (repo / "src" / f"{n}.py").open("a") as f:
            f.write("x\n")


@functools.cache
def touched_tree(repo, *names):
    """The tree of `repo` once the card's work touched `names` (`touch`), read once for a test: the same names on the same commit give the
    same tree, and a history of fifty cards read it fifty times, each a handful of git processes."""
    touch(repo, *names)
    return tree_of(repo)


def finish(w, n, at, to="done"):
    w.at = at
    w.cards.set(n, Change.to_state(to))


def take(w, repo, n, report=None, *touching):
    w.cards.write(n, Measure(touched_tree(repo, *touching), report=report))


def last(w, n):
    return next(r for r in reversed(Journal(w.ledger).of(f"card:{n}")) if r.kind == "measured")


def rows_of(w, n):
    return {r.metric: r for r in w.cards.get(n).measure.rows}


def named(figures):
    return {f.name: f.value for f in figures}


def report(python, total=98.0, **more):
    return json.dumps({"complexity.python": python, "coverage.total": total, **more})


def test_the_delta_of_each_named_number_is_against_the_last_card_that_ended_in_success(board, repo):
    for n, (day, python) in enumerate([(1, 20), (2, 22), (3, 25)], 1):  # three reference cards: the last to end is the reference
        c = card(board)
        take(board, repo, c, report(python, 98.0 + n / 10, **{"debts.lists": 90 + n, "time.total": 100 + 10 * n}), "hot")
        finish(board, c, f"2026-11-0{day}T12:00:00Z")
    current = card(board)
    take(board, repo, current, report(24, 98.5, **{"debts.lists": 91, "time.total": 150, "made.up": 7}), "hot")
    rows = rows_of(board, current)
    assert named(rows["complexity"].card) == {"python_delta": -1}  # 24 against 25, not against the mean
    assert named(rows["coverage"].card)["total_delta"] == 0.2  # 98.5 against 98.3, rounded: no float noise
    assert named(rows["debts"].card) == {"lists_delta": -2}  # a figure the report gave once is compared only with the one both have
    assert named(rows["tests"].card) == {"time.total_delta": 20}  # the durations are named numbers like the others
    assert "made.up_delta" not in {f.name for r in rows.values() for f in r.card or []}


def test_the_reference_gives_nothing_when_it_has_not_the_figure_and_the_card_is_the_first(board, repo):
    first = card(board)
    take(board, repo, first, report(20))
    assert rows_of(board, first)["complexity"].card is None  # no reference: absent, never 0
    finish(board, first, "2026-11-01T12:00:00Z")
    second = card(board)
    take(board, repo, second, '{"debts.lists": 5}')
    rows = rows_of(board, second)
    assert rows["complexity"].card is None and named(rows["debts"].repo) == {"lists": 5} and rows["debts"].card is None


def test_a_card_under_way_or_failed_is_not_a_reference(board, repo):
    ref = card(board)
    take(board, repo, ref, report(20))
    finish(board, ref, "2026-11-01T12:00:00Z")
    failed, under_way = card(board), card(board)
    take(board, repo, failed, report(99))
    finish(board, failed, "2026-11-02T12:00:00Z", "dropped")
    take(board, repo, under_way, report(98))
    current = card(board)
    take(board, repo, current, report(21))
    assert named(rows_of(board, current)["complexity"].card) == {"python_delta": 1}  # against the card that ended in success


def test_the_reference_is_the_last_measure_of_a_card_and_never_the_card_measured(board, repo):
    one, two = card(board), card(board)
    for n, python, day in ((one, 10, 1), (two, 30, 2)):
        take(board, repo, n, report(python))
        take(board, repo, n, report(python + 1))  # its last measure is the one that counts
        finish(board, n, f"2026-11-0{day}T12:00:00Z")
    take(board, repo, two, report(35))  # measured again once it has ended: against the card before it
    assert named(rows_of(board, two)["complexity"].card) == {"python_delta": 24}  # 35 against 11
    assert rows_of(board, one)["complexity"].card is None  # the first to end had none


def test_a_card_of_another_board_is_not_a_reference(board, repo):
    board.define("autre", BOARD.replace("Reference", "Autre"))
    other = board.cards.create(NewCard(title="Ailleurs", board="autre")).id
    board.cards.write(str(other), Measure(tree_of(repo), report=report(1)))
    finish(board, str(other), "2026-11-01T12:00:00Z")
    current = card(board)
    take(board, repo, current, report(2))
    assert rows_of(board, current)["complexity"].card is None


def test_a_delta_is_frozen_in_the_line_whatever_card_ends_after(board, repo):
    ref = card(board)
    take(board, repo, ref, report(20))
    finish(board, ref, "2026-11-01T12:00:00Z")
    current = card(board)
    take(board, repo, current, report(23))
    before = last(board, current).data
    finish(board, current, "2026-11-02T12:00:00Z")  # it ends, and becomes the reference of the next
    later = card(board)
    take(board, repo, later, report(50))
    finish(board, later, "2026-11-03T12:00:00Z")
    assert named(rows_of(board, current)["complexity"].card) == {"python_delta": 3}
    assert last(board, current).data == before
    assert named(rows_of(board, later)["complexity"].card) == {"python_delta": 27}  # the next card reads the new reference


def test_the_hot_spots_weigh_the_cards_that_touched_a_file_by_its_lines_and_the_card_gets_those_it_touches(board, repo):
    for touching, day in ((("a", "b", "d"), 1), (("a", "b", "e"), 2), (("a", "c", "f", "g"), 3)):
        c = card(board)
        take(board, repo, c, None, *touching)
        finish(board, c, f"2026-11-0{day}T12:00:00Z")
    current = card(board)
    take(board, repo, current, None, "a", "c")  # in its tree a has 11 lines and c 7
    hot = j.measurement(last(board, current)).hot
    # a: 3 cards x 11, b: 2 x 8, c: 1 x 7 (the card measured is not counted), d: 5, e: 4; f and g leave the first five
    assert [(p, n, lines) for p, n, lines in hot] == [
        ("src/a.py", 3, 11),
        ("src/b.py", 2, 8),
        ("src/c.py", 1, 7),
        ("src/d.py", 1, 5),
        ("src/e.py", 1, 4),
    ]
    row = rows_of(board, current)["hotspots"]
    assert named(row.repo) == {"top5_share": 0.93}  # 65 of 70 (a card's own touch does not weigh)
    assert row.files == ["src/a.py", "src/c.py"] and named(row.card) == {"touched": 2}


def test_a_board_with_no_card_ended_in_success_has_no_hot_spot(board, repo):
    current = card(board)
    take(board, repo, current, None, "a")
    row = rows_of(board, current)["hotspots"]
    assert row.card is None and row.repo is None and row.files == [] and j.measurement(last(board, current)).hot == ()


def test_the_hot_spots_read_the_last_fifty_cards_that_ended_in_success(board, repo):
    for i in range(51):  # the oldest touched old.py alone, the fifty after it hot.py
        c = card(board)
        take(board, repo, c, None, *(["old"] if i == 0 else ["hot"]))
        finish(board, c, f"2026-11-{1 + i // 24:02d}T{i % 24:02d}:00:00Z")
    current = card(board)
    take(board, repo, current, None, "hot")
    hot = j.measurement(last(board, current)).hot
    assert [(p, n) for p, n, _ in hot] == [("src/hot.py", 50)]  # old.py is out of the window of fifty


def measured_at(w, repo, n, at, rep=None, *touching):
    w.at = at
    take(w, repo, n, rep, *touching)


def test_the_trend_is_the_final_measures_of_the_cards_ended_in_success_in_the_order_of_their_end(board, repo):
    late, early, failed, no_measure, under_way = (card(board) for _ in range(5))
    measured_at(board, repo, late, "2026-11-03T08:00:00Z", report(30, **{"debts.lists": 90}), "a")
    measured_at(board, repo, late, "2026-11-03T09:00:00Z", report(31, **{"debts.lists": 91}), "a")  # its last measure is the point
    measured_at(board, repo, early, "2026-11-01T08:00:00Z", report(20), "b")
    measured_at(board, repo, failed, "2026-11-02T08:00:00Z", report(99), "c")
    measured_at(board, repo, under_way, "2026-11-04T08:00:00Z", report(98), "d")
    finish(board, late, "2026-11-03T12:00:00Z")  # ends after `early`, though it was measured first
    finish(board, early, "2026-11-02T12:00:00Z")
    finish(board, failed, "2026-11-02T13:00:00Z", "dropped")
    finish(board, no_measure, "2026-11-02T14:00:00Z")  # ended in success with no measure: no point
    t = board.cards.reads.trend("reference")
    assert [p.card for p in t.points] == [int(early), int(late)] and [p.at for p in t.points] == [
        "2026-11-02T12:00:00Z",
        "2026-11-03T12:00:00Z",
    ]
    first, second = t.points
    assert first.commit and first.values["lines.source"] == 47 and first.values["complexity.python"] == 20
    assert second.values["complexity.python"] == 31 and second.values["debts.lists"] == 91  # the repository's reading, not the card's
    assert "complexity.python_delta" not in second.values and "lines.source_added" not in second.values
    assert "coverage.patch_covered" not in first.values  # a figure the report did not give is absent, never 0


def test_the_trend_gives_the_five_hot_spots_of_its_last_point_and_their_share(board, repo):
    for touching, day in ((("a", "b", "d"), 1), (("a", "b", "e"), 2), (("a", "c", "f", "g"), 3)):
        c = card(board)
        measured_at(board, repo, c, f"2026-11-0{day}T08:00:00Z", None, *touching)
        finish(board, c, f"2026-11-0{day}T12:00:00Z")
    t = board.cards.reads.trend("reference")
    final = j.measurement(last(board, str(t.points[-1].card)))
    assert [(h.path, h.cards, h.lines) for h in t.hot] == list(final.hot) and t.hot_share == final.hot_share
    assert [h.path for h in t.hot] == [
        "src/a.py",
        "src/b.py",
        "src/d.py",
        "src/e.py",
    ]  # the two cards before it: c, f and g were not touched then


def test_the_trend_of_a_board_with_no_measure_is_empty_and_a_ghost_board_is_not_found(board):
    t = board.cards.reads.trend("reference")
    assert (t.board, t.points, t.hot, t.hot_share, t.time_median_s) == ("reference", [], [], 0.0, None)
    with pytest.raises(Exception, match="ghost"):
        board.cards.reads.trend("ghost")


def test_the_trend_lists_the_tracked_figures_even_with_no_card_measured(world):
    world.define("reference", BOARD + '[targets.usual]\ndebts = { side = "high" }\ncoverage = { side = "low", low = 80 }\n')
    t = world.cards.reads.trend("reference")
    assert t.points == []
    assert [(u.name, u.side, u.low, u.high) for u in t.usual] == [("coverage", "low", 80, None), ("debts", "high", None, None)]


def test_a_board_without_usual_has_an_empty_list(board):
    assert board.cards.reads.trend("reference").usual == []


def test_the_median_duration_reads_every_measure_of_the_board_of_the_last_seven_days(board, repo):
    cards = [card(board) for _ in range(5)]
    for n, at, total in zip(
        cards,
        ("2026-11-01T08:00:00Z", "2026-11-14T08:00:00Z", "2026-11-15T08:00:00Z", "2026-11-18T08:00:00Z", "2026-11-19T08:00:00Z"),
        (999, 100, 300, 200, 400),
        strict=True,
    ):
        measured_at(board, repo, n, at, json.dumps({"time.total": total}), "a")
    measured_at(board, repo, cards[4], "2026-11-19T09:00:00Z", json.dumps({}), "a")  # no duration: counts for none
    finish(board, cards[1], "2026-11-16T12:00:00Z")  # one ended, the others under way: the median reads them all
    board.at = "2026-11-20T10:00:00Z"
    # seven days before now is 11-13T10:00: the measure of 11-01 is out
    assert board.cards.reads.trend("reference").time_median_s == 250  # 100, 200, 300, 400
    board.at = "2026-11-27T10:00:00Z"
    assert board.cards.reads.trend("reference").time_median_s is None  # all older than a week


def test_the_trend_keeps_the_last_fifty_points(board, repo):
    for i in range(52):
        c = card(board)
        measured_at(board, repo, c, f"2026-11-{1 + i // 24:02d}T{i % 24:02d}:00:00Z", None, "a")
        finish(board, c, f"2026-11-{1 + i // 24:02d}T{i % 24:02d}:30:00Z")
    t = board.cards.reads.trend("reference")
    assert len(t.points) == 50 and t.points[-1].at == "2026-11-03T03:30:00Z"


def test_a_measure_keeps_the_card_it_is_compared_with(board, repo):
    one, two = card(board), card(board)
    for n, day in ((one, 1), (two, 2)):
        take(board, repo, n, report(10))
        finish(board, n, f"2026-11-0{day}T12:00:00Z")
    failed = card(board)
    take(board, repo, failed, report(10))
    finish(board, failed, "2026-11-03T12:00:00Z", "dropped")  # a failure ended last: not a reference
    current = card(board)
    take(board, repo, current, report(11))
    assert board.cards.get(current).measure.reference == int(two)  # the last card ended in success with a measure, not another
    assert j.measurement(last(board, current)).reference == int(two)


def test_the_first_measure_of_a_board_keeps_no_reference(board, repo):
    first = card(board)
    take(board, repo, first, report(10))
    assert board.cards.get(first).measure.reference is None
    assert j.measurement(last(board, first)).reference is None


TRACKED = BOARD + '[targets.usual]\nlines = { side = "high" }\n'  # the figure of `lines` is what the card added: one per file touched


def history(w, repo, fast=0, full=0, bare=0, size=2, other=3):
    """Finished cards, measured: `fast` and `full` by their suite (each touching `size` files, or `other` for the ones of the other
    suite), `bare` without a suite. Ends are one hour apart, the oldest first: the first made is the oldest."""
    made: list[tuple[Literal["fast", "full"], int]] = [("fast", size)] * fast + [("full", other)] * full
    for i, (suite, files) in enumerate(made):
        c = card(w)
        w.cards.write(c, Measure(touched_tree(repo, *"abcdefg"[:files]), suite=suite))
        finish(w, c, f"2026-11-{1 + i // 24:02d}T{i % 24:02d}:00:00Z")
    tree = tree_of(repo)  # as the last card left it
    for i in range(bare):  # a line written before suites were kept: no `suite` key
        c = card(w)
        w.cards.write(c, Measure(tree, suite="fast"))
        w.at = f"2026-12-{1 + i // 24:02d}T{i % 24:02d}:00:00Z"
        w.cards.set(c, Change.to_state("done"))
        [e] = [x for x in Journal(w.ledger).of(f"card:{c}") if x.kind == "measured"]
        with w.ledger.lock, w.ledger.transaction():
            Journal(w.ledger).write(
                Entry(e.owner, w.at, e.actor, "measured", e.text, data={**e.data, "suite": "", "source_added": str(size)})
            )


def take_fast(w, repo, n, *touching):
    w.cards.write(n, Measure(touched_tree(repo, *touching), suite="fast"))


def usual_of(w, n, metric="lines"):
    return rows_of(w, n)[metric].usual


def test_a_measure_freezes_the_usual_range_of_its_suite_without_the_other_suite_or_itself(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=9, full=3)
    current = card(board)
    take_fast(board, repo, current, "a", "b")
    u = usual_of(board, current)
    assert (u.low, u.high, u.n) == (2, 2, 9)  # the nine fast cards, not the three full ones, not itself


def test_a_rare_suite_is_not_starved_by_the_window_of_fifty(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=8, full=50)  # the fifty full cards ended after the eight fast ones
    current = card(board)
    take_fast(board, repo, current, "a", "b")
    assert usual_of(board, current).n == 8


def test_a_line_with_no_suite_enters_no_history(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=3, bare=6)
    current = card(board)
    take_fast(board, repo, current, "a", "b")
    assert usual_of(board, current).n == 3


def test_a_usual_range_stays_frozen_when_other_cards_end_after_it(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=9)
    current = card(board)
    take_fast(board, repo, current, "a", "b")
    before = usual_of(board, current)
    history(board, repo, fast=5, size=5)
    assert usual_of(board, current) == before


def test_a_line_written_without_usual_has_no_range(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=9)
    current = card(board)
    take_fast(board, repo, current, "a", "b")
    [e] = [x for x in Journal(board.ledger).of(f"card:{current}") if x.kind == "measured"]
    old = Entry(e.owner, e.at, e.actor, e.kind, e.text, data={k: v for k, v in e.data.items() if k != "usual"})
    assert {r.metric: r for r in j.card_measure(old).rows}["lines"].usual is None


def test_a_board_that_tracks_nothing_freezes_no_range(board, repo):
    history(board, repo, fast=9)
    current = card(board)
    take_fast(board, repo, current, "a", "b")
    assert all(r.usual is None for r in board.cards.get(current).measure.rows)


def tracked_of(w, name="lines"):
    return next(u for u in w.cards.reads.trend("reference").usual if u.name == name)


def test_the_trend_bands_a_tracked_figure_with_what_learn_gives_on_its_suite_and_leaves_the_other_suite_out(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=10, full=2)
    last_fast = card(board)
    take_fast(board, repo, last_fast, "a", "b")
    finish(board, last_fast, "2026-12-01T00:00:00Z")  # the last to end is a fast one: the suite of the band
    t = tracked_of(board)
    assert t.suite == "fast"
    assert (t.range.low, t.range.high, t.range.n) == (2, 2, 11)  # the eleven fast cards of 2 files
    assert len(t.points) == 13 and [p.counted for p in t.points].count(False) == 2
    assert [p.value for p in t.points if not p.counted] == [3, 3]  # the two full ones


def test_the_points_of_a_tracked_figure_run_oldest_first_with_their_card_their_end_and_their_value(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=3, full=1)
    t = tracked_of(board)
    assert [p.value for p in t.points] == [2, 2, 2, 3]
    assert [p.at for p in t.points] == [f"2026-11-01T0{i}:00:00Z" for i in range(4)]
    assert [p.counted for p in t.points] == [False, False, False, True]  # the board's suite is the last card's, the full one
    assert t.suite == "full"


def test_a_line_with_no_suite_is_never_counted_and_a_range_short_of_eight_is_empty(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, bare=2)
    t = tracked_of(board)
    assert t.suite == ""
    assert t.range.low is None and t.range.high is None and t.range.n == 0
    assert not any(p.counted for p in t.points)
    for i in range(5):  # five fast cards end after the bare ones: the board's suite is the fast one, with too few cards
        c = card(board)
        take_fast(board, repo, c, "a", "b")
        finish(board, c, f"2026-12-10T0{i}:00:00Z")
    t = tracked_of(board)
    assert t.suite == "fast" and (t.range.low, t.range.high, t.range.n) == (None, None, 5)  # five fast cards: short of eight


def test_a_fixed_target_is_the_band_with_no_history_behind_it(board, repo):
    board.define("reference", BOARD + '[targets.usual]\nlines = { side = "high", high = 5 }\n')
    history(board, repo, fast=10)
    t = tracked_of(board)
    assert (t.range.low, t.range.high, t.range.n) == (None, 5, 0)
    assert len(t.points) == 10 and all(p.counted for p in t.points)  # the suite's points are drawn full under a fixed target
    c = card(board)
    touch(repo, "a")
    board.cards.write(c, Measure(tree_of(repo), suite="full"))
    finish(board, c, "2026-12-05T00:00:00Z")
    assert [p.counted for p in tracked_of(board).points].count(False) == 10  # the board's suite is now the full one: the fast ones are out


def test_a_board_with_no_measure_keeps_its_tracked_figures_without_points_and_with_no_history(world):
    world.define("reference", TRACKED)
    t = tracked_of(world)
    assert t.points == [] and t.suite == "" and (t.range.low, t.range.high, t.range.n) == (None, None, 0)
    assert "range_min" not in world.cards.reads.trend("reference").model_dump()
    assert tracked_of(world).range.need == 8


def test_cost_lead_and_stay_have_no_range_and_no_points_in_the_trend(board, repo):
    board.define("reference", BOARD + '[targets.usual]\ncost = { side = "high" }\n')
    history(board, repo, fast=3)
    t = tracked_of(board, "cost")
    assert t.range is None and t.points == []


def test_without_a_tracked_figure_the_trend_is_what_it_was(board, repo):
    for i, lines in enumerate((49000, 49400)):
        c = card(board)
        measured_at(board, repo, c, f"2026-11-0{i + 1}T08:00:00Z", report(lines))
        finish(board, c, f"2026-11-0{i + 1}T12:00:00Z")
    t = board.cards.reads.trend("reference")
    assert t.usual == [] and [p.values["complexity.python"] for p in t.points] == [49000, 49400]
    assert t.model_dump().keys() == {"board", "points", "hot", "hot_share", "time_median_s", "usual"}


def out_of(w, n, metric="lines"):
    r = rows_of(w, n)[metric]
    return (r.out, r.delta, r.side, r.source)


def test_a_figure_above_its_usual_range_on_a_watched_side_is_out_with_its_gap_and_its_source(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=9)  # a usual range of one point: two files
    current = card(board)
    take_fast(board, repo, current, "a", "b", "c", "d")
    assert out_of(board, current) == (True, 2, "high", "usual")


def test_a_figure_inside_its_range_or_of_a_board_that_tracks_nothing_is_not_out(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=9)
    current = card(board)
    take_fast(board, repo, current, "a", "b")
    assert out_of(board, current) == (False, 0, "high", "usual")
    assert out_of(board, current, "coverage") == (False, 0, None, "")  # untracked: nothing read


def test_a_figure_with_no_range_yet_is_not_out(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=3)
    current = card(board)
    take_fast(board, repo, current, "a", "b", "c", "d")
    assert out_of(board, current) == (False, 0, "high", "usual")


def test_a_fixed_target_wins_and_the_row_carries_its_bound(board, repo):
    board.define("reference", BOARD + '[targets.usual]\nlines = { side = "high", high = 3 }\n')
    history(board, repo, fast=9)
    current = card(board)
    take_fast(board, repo, current, "a", "b", "c", "d")
    assert out_of(board, current) == (True, 1, "high", "target")
    assert (u := usual_of(board, current)) is not None and (u.high, u.n) == (3, 0)


def state_of(w, n, metric="lines"):
    return rows_of(w, n)[metric].state


def test_each_reading_says_its_state_so_that_no_reader_deduces_it_from_the_bounds(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=9)
    current = card(board)
    take_fast(board, repo, current, "a", "b", "c", "d")
    assert state_of(board, current) == "out"
    assert state_of(board, current, "coverage") == "absent"  # untracked and no value: absent, never 0
    take_fast(board, repo, current, "a", "b")
    assert state_of(board, current) == "in"


def test_a_tracked_reading_with_no_range_yet_is_short_and_an_absent_one_is_absent(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=3)
    current = card(board)
    take_fast(board, repo, current, "a", "b", "c", "d")
    assert state_of(board, current) == "short"
    assert rows_of(board, current)["structure"].reads == "absent" and state_of(board, current, "structure") == "absent"


def test_being_out_refuses_nothing_and_writes_nothing(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=9)
    current = card(board)
    take_fast(board, repo, current, "a", "b", "c", "d")
    before = len(Journal(board.ledger).of(f"card:{current}"))
    detail = board.cards.get(current)
    assert out_of(board, current)[0] and detail.moves == board.cards.get(current).moves
    assert len(Journal(board.ledger).of(f"card:{current}")) == before


def sig(w, n):
    s = w.cards.get(n).signal
    return (s.out, s.of, s.unranged, s.n, s.need)


def test_the_signal_counts_the_figures_out_of_the_last_measure_once(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=9)
    current = card(board)
    take_fast(board, repo, current, "a", "b", "c", "d")
    assert sig(board, current) == (1, 1, 0, 0, USUAL_MIN)  # one tracked figure read, and it is out
    s = board.cards.get(current).signal
    assert (s.outside, s.others) == (True, 0)  # the brick says the card is out and how many others are not: the console counts nothing
    take_fast(board, repo, current, "a", "b")  # a newer line: the signal follows the last measure
    assert sig(board, current) == (0, 1, 0, 0, USUAL_MIN)
    s = board.cards.get(current).signal
    assert (s.outside, s.others) == (False, 1)


def test_the_signal_says_when_every_figure_read_is_within_its_range_and_only_then(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=9)
    current = card(board)
    assert board.cards.get(current).signal.within is False  # nothing read: not « all in range »
    take_fast(board, repo, current, "a", "b")
    assert board.cards.get(current).signal.within is True
    take_fast(board, repo, current, "a", "b", "c", "d")
    assert board.cards.get(current).signal.within is False  # one is out


def test_a_figure_with_no_range_yet_is_not_within_a_range_either(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=3)
    current = card(board)
    take_fast(board, repo, current, "a", "b", "c", "d")
    assert board.cards.get(current).signal.within is False


def test_a_figure_with_no_range_yet_is_counted_unranged_with_the_fewest_values_behind_it(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=3)
    current = card(board)
    take_fast(board, repo, current, "a", "b", "c", "d")
    assert sig(board, current) == (0, 1, 1, 3, USUAL_MIN)


def test_a_card_never_measured_or_on_a_board_that_tracks_nothing_signals_nothing(board, repo):
    current = card(board)
    assert sig(board, current) == (0, 0, 0, 0, USUAL_MIN)
    take_fast(board, repo, current, "a", "b", "c", "d")
    assert sig(board, current) == (0, 0, 0, 0, USUAL_MIN)


def test_a_cost_lead_or_stay_above_its_target_is_out_with_the_figures_of_the_measure(board, repo):
    board.define("reference", BOARD + '[targets]\nlead = { work = "1m" }\n[targets.usual]\nlines = { side = "high" }\n')
    history(board, repo, fast=9)
    current = card(board)
    take_fast(board, repo, current, "a", "b")
    board.at = "2030-01-01T00:00:00Z"
    assert sig(board, current) == (1, 2, 0, 0, USUAL_MIN)  # the lead is over its target; the measure's figure is inside its range


def tiles(w) -> dict[int, int]:
    """`PlacedCard.out` of every card the board places, by number."""
    on = w.cards.reads.on_board("reference")
    return {p.card.id: p.out for col in on.columns for s in col.states for p in s.cards} | {p.card.id: p.out for p in on.strays}


def test_a_tile_counts_the_figures_out_of_range_as_the_page_of_the_card_does(board, repo):
    board.define("reference", BOARD + '[targets]\nlead = { work = "1m" }\n[targets.usual]\nlines = { side = "high" }\n')
    history(board, repo, fast=9)
    inside, above, never = card(board), card(board), card(board)
    take_fast(board, repo, inside, "a", "b")
    take_fast(board, repo, above, "a", "b", "c", "d")
    for when in ("2026-12-01T00:00:00Z", "2030-01-01T00:00:00Z"):  # the lead of each card is over its target in the second
        board.at = when
        figures = tiles(board)
        for n in (inside, above, never):
            assert figures[int(n)] == board.cards.get(n).signal.out
    assert [tiles(board)[int(n)] for n in (inside, above, never)] == [1, 2, 1]


def test_a_tile_in_range_or_never_measured_is_unmarked_and_follows_the_last_measure(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=9)
    current = card(board)
    assert tiles(board)[int(current)] == 0
    take_fast(board, repo, current, "a", "b", "c", "d")
    assert tiles(board)[int(current)] == 1
    take_fast(board, repo, current, "a", "b")
    assert tiles(board)[int(current)] == 0


def test_a_finished_card_keeps_its_mark_and_an_archived_one_is_not_on_the_board(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=9)
    current = card(board)
    take_fast(board, repo, current, "a", "b", "c", "d")
    finish(board, current, "2026-12-02T00:00:00Z")
    assert tiles(board)[int(current)] == board.cards.get(current).signal.out == 1
    board.cards.set(current, Change.archived())
    assert int(current) not in tiles(board)


def test_the_tile_marks_nothing_in_the_journal_and_tells_no_one(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=9)
    current = card(board)
    take_fast(board, repo, current, "a", "b", "c", "d")
    before = len(Journal(board.ledger).of(f"card:{current}"))
    assert tiles(board)[int(current)] == 1
    assert len(Journal(board.ledger).of(f"card:{current}")) == before


def listed(w, **asked):
    return w.cards.list(board="reference", activity=True, **asked)


def test_the_list_counts_the_cards_marked_on_every_page_and_marks_each_as_its_tile_is(board, repo):
    board.define("reference", BOARD + '[targets]\nlead = { work = "1m" }\n[targets.usual]\nlines = { side = "high" }\n')
    history(board, repo, fast=9)
    inside, above, never = card(board), card(board), card(board)
    take_fast(board, repo, inside, "a", "b")
    take_fast(board, repo, above, "a", "b", "c", "d")
    for when in ("2026-12-01T00:00:00Z", "2030-01-01T00:00:00Z"):
        board.at = when
        whole = listed(board)
        figures = tiles(board)  # the tile's count, `PlacedCard.out`: one rule for the tile and the list
        assert {c.id: whole.outs.get(c.id, 0) for c in whole.cards} == {c.id: figures[c.id] for c in whole.cards}
        assert whole.out == sum(1 for n in whole.outs.values() if n)
        assert (
            all(whole.outs.values()) and whole.has_out
        )  # only the cards that are out are named, whatever their activity; the brick says if any is
        for offset in range(0, whole.total):  # one card a page: the count is the same on each
            page = listed(board, limit=1, offset=offset)
            assert page.out == whole.out and len(page.cards) == 1
    assert [whole.outs[int(n)] for n in (inside, above, never)] == [1, 2, 1]  # the tiles' counts, on every page


def test_a_list_with_nothing_out_counts_zero_and_marks_none(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=9)
    current = card(board)
    take_fast(board, repo, current, "a", "b")
    shown = listed(board)
    assert shown.out == 0 and not any(shown.outs.values())
    bare = board.cards.list(board="reference")  # no activity asked: nothing read, nothing marked
    assert bare.out == 0 and not bare.outs


def test_the_list_reads_the_measured_lines_once_whatever_the_number_of_cards(board, repo):
    board.define("reference", TRACKED)
    history(board, repo, fast=9)
    for _ in range(12):
        take_fast(board, repo, card(board), "a", "b", "c", "d")

    def reads() -> int:
        sent: list[str] = []
        board.ledger.db.set_trace_callback(sent.append)
        try:
            listed(board, limit=5)
        finally:
            board.ledger.db.set_trace_callback(None)
        return sum(1 for s in sent if "FROM journal" in s and "MAX(id)" in s and '["measured"]' in s)

    assert reads() == 1
    assert listed(board, limit=5).out == 12  # and the twelve cards past the measures of the history are out
