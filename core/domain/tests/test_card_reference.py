"""A measure against its reference and the hot spots (ADR 0070): at the writing, in its transaction, the card's measure is compared with the
last measure of the last card of its board that ended in success (the card measured left out), and the files most touched by the last 50 such
cards are weighed. What is computed is kept in the line, frozen: it says `next` as it was then. Through the interface, on an in-memory
ledger and a real repository."""

import json
import subprocess

import pytest

from debussy.card import NewCard
from debussy.card import journal as j
from debussy.journal import Journal

BOARD = """
[board]
name = "Reference"

[[types]]
id = "work"
orchestrator = "card-orchestrator"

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


def finish(w, n, at, to="done"):
    w.at = at
    w.cards.set_state(n, to)


def take(w, repo, n, report=None, *touching):
    touch(repo, *touching)
    w.cards.measure(n, repo, report=report)


def last(w, n):
    return next(r for r in reversed(Journal(w.ledger).of(f"card:{n}")) if r.kind == "measured")


def rows_of(w, n):
    return {r.metric: r for r in w.cards.get(n).measure}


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
    board.cards.measure(str(other), repo, report=report(1))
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
