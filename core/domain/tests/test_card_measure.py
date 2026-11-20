"""A card's measure (ADR 0070): a line `measured` of its journal, computed by Debussy from the tree the module Git reads, written for the
card of the session that asks and no other, told to no one. Through the interface, on an in-memory ledger and a real repository."""

import subprocess

import pytest

from debussy.card import NewCard
from debussy.card import journal as j
from debussy.cycle import fold
from debussy.journal import Journal
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Mesure"

[[types]]
id = "work"
orchestrator = "card-orchestrator"

[[states]]
id = "build"
"""

IDENT = ["-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false"]


@pytest.fixture
def repo(tmp_path):
    """A clone whose `origin/HEAD` is `main`, holding a source file, a test, a doc and a lockfile; the card's work not yet committed."""
    origin, clone = tmp_path / "origin", tmp_path / "clone"
    subprocess.run(["git", "init", "-q", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "clone", "-q", str(origin), str(clone)], check=True, capture_output=True)

    def g(*args):
        subprocess.run(["git", "-C", str(clone), *IDENT, *args], check=True, capture_output=True)

    for path, text in {
        "src/a.py": "1\n2\n3\n",
        "tests/test_a.py": "1\n2\n",
        "web/b.ts": "x\n",
        "web/b.test.ts": "x\ny\n",
        "README.md": "a\nb\nc\nd\n",
        "uv.lock": "l\n",
    }.items():
        (clone / path).parent.mkdir(parents=True, exist_ok=True)
        (clone / path).write_text(text)
    g("add", "-A")
    g("commit", "-q", "-m", "base")
    g("update-ref", "refs/remotes/origin/main", "HEAD")
    g("remote", "set-head", "origin", "main")
    (clone / "src" / "a.py").write_text("1\n2\n3\n4\n5\n6\n")  # +3 source
    (clone / "tests" / "test_a.py").write_text("1\n")  # -1 test
    (clone / "README.md").write_text("changed\n")  # a doc: not measured
    return clone


@pytest.fixture
def two(world):
    world.define("mesure", BOARD)
    world.cards.create(NewCard(title="Une", board="mesure"))
    world.cards.create(NewCard(title="Deux", board="mesure"))
    return world


def lines_of(w, card):
    return [e for e in Journal(w.ledger).of(f"card:{card}") if e.kind == "measured"]


def session_of(w, card):
    return Caller("session", w.cards.get(str(card)).orchestrator.id)


def test_a_card_is_measured_by_one_line_that_says_its_commit_its_figures_and_the_state_of_its_tree(two, repo):
    line = two.cards.measure("1", repo, session_of(two, 1))
    [e] = lines_of(two, 1)
    m = j.measurement(e)
    assert (
        line.kind == "measured"
        and line.text == e.text == f"mesure {m.commit} : source +3 \N{MINUS SIGN}0, test +0 \N{MINUS SIGN}1 (non commité)"
    )
    assert m.dirty and m.base and m.base == m.commit  # the work is not committed: the base is the commit
    assert (m.lines, m.added, m.removed) == ({"source": 7, "test": 3}, {"source": 3, "test": 0}, {"source": 0, "test": 1})
    assert [(t.path, t.kind, t.lines, t.added, t.removed) for t in m.files] == [
        ("src/a.py", "source", 6, 3, 0),
        ("tests/test_a.py", "test", 1, 0, 1),
    ]  # the doc changed is no file measured


def test_a_file_has_the_kind_of_its_path_for_every_language_and_the_rest_is_not_measured(two, repo):
    for path in (
        "web/c.spec.ts",
        "pkg/foo_test.go",
        "e2e/run.mjs",
        "lib/__tests__/x.js",
        "lib/util.go",
        "app/test_x.py",
        "docs/a.md",
        "a.lock",
    ):
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text("1\n")
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    two.cards.measure("1", repo)
    kinds = {t.path: t.kind for t in j.measurement(lines_of(two, 1)[0]).files}
    assert kinds == {
        "app/test_x.py": "test",
        "e2e/run.mjs": "test",
        "lib/__tests__/x.js": "test",
        "lib/util.go": "source",
        "pkg/foo_test.go": "test",
        "src/a.py": "source",
        "tests/test_a.py": "test",
        "web/c.spec.ts": "test",
    }


def test_the_same_tree_measured_twice_gives_the_same_figures(two, repo):
    two.cards.measure("1", repo)
    two.cards.measure("1", repo)
    first, second = lines_of(two, 1)
    assert first.data == second.data and first.text == second.text and first.id != second.id


def test_a_committed_tree_says_so(two, repo):
    subprocess.run(["git", "-C", str(repo), *IDENT, "commit", "-q", "-am", "work"], check=True, capture_output=True)
    assert two.cards.measure("1", repo).text.endswith("(commité)")


def test_a_measure_changes_nothing_a_board_judges_a_card_on(two, repo):
    facts = fold(Journal(two.ledger).of("card:1"))
    state = two.cards.get("1").card.state
    two.cards.measure("1", repo, session_of(two, 1))
    assert fold(Journal(two.ledger).of("card:1")) == facts and two.cards.get("1").card.state == state


def test_a_session_measures_its_own_card_alone(two, repo):
    mine = session_of(two, 1)
    with pytest.raises(DomainError) as e:
        two.cards.measure("2", repo, mine)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "NOT_YOURS") and lines_of(two, 2) == []


def test_an_archived_card_is_not_measured(two, repo):
    two.cards.archive("1")
    with pytest.raises(DomainError) as e:
        two.cards.measure("1", repo)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "ARCHIVED") and lines_of(two, 1) == []


def test_a_folder_git_says_nothing_of_is_not_found_and_writes_nothing(two, tmp_path):
    with pytest.raises(DomainError) as e:
        two.cards.measure("1", tmp_path / "nowhere")
    assert (e.value.kind, e.value.code) == (Kind.NOT_FOUND, "TREE") and lines_of(two, 1) == []


def test_a_card_that_does_not_exist_is_not_found(two, repo):
    with pytest.raises(DomainError) as e:
        two.cards.measure("9", repo)
    assert e.value.kind == Kind.NOT_FOUND


# ---- the report of named numbers (ADR 0070): the repository's step writes it, Card keeps it without reading any tool's format

REPORT = (
    '{"coverage.total": 98.4, "coverage.lines": 98.8, "coverage.branches": 96.4, "coverage.patch_covered": 9, "coverage.patch_total": 10,'
)
REPORT += ' "complexity.python": 22, "complexity.console": 15, "debts.lists": 92, "debts.escapes": 30, "made.up": 7}'


def rows_of(w, card=1):
    return {r.metric: r for r in w.cards.get(str(card)).measure}


def named(figures):
    return {f.name: f.value for f in figures}


def test_a_report_gives_the_coverage_the_complexity_and_the_debts_of_the_measure(two, repo):
    line = two.cards.measure("1", repo, report=REPORT)
    rows = rows_of(two)
    assert named(rows["coverage"].repo) == {"total": 98.4, "lines": 98.8, "branches": 96.4}
    assert named(rows["coverage"].card) == {"patch_covered": 9, "patch_total": 10}
    assert named(rows["complexity"].repo) == {"python": 22, "console": 15}
    assert named(rows["debts"].repo) == {"lists": 92, "escapes": 30}
    assert rows["complexity"].card is None and rows["debts"].card is None  # their delta waits for a reference
    assert "rapport" not in line.text


def test_a_name_the_core_does_not_know_is_kept_in_the_line_and_shown_nowhere(two, repo):
    two.cards.measure("1", repo, report=REPORT)
    assert j.measurement(lines_of(two, 1)[0]).report["made.up"] == 7
    shown = {f.name for r in rows_of(two).values() for f in [*(r.card or []), *(r.repo or [])]}
    assert "made.up" not in shown and not any("made" in n for n in shown)


def test_a_metric_the_report_omits_is_absent_never_zero(two, repo):
    two.cards.measure("1", repo, report='{"complexity.python": 0}')
    rows = rows_of(two)
    assert named(rows["complexity"].repo) == {"python": 0}  # a measured zero is a measure
    assert rows["coverage"].card is None and rows["coverage"].repo is None and rows["debts"].repo is None


def test_a_value_that_is_no_finite_number_is_ignored(two, repo):
    bad = '{"coverage.total": NaN, "coverage.lines": Infinity, "debts.lists": true, "debts.escapes": "30", "complexity.python": null, "complexity.console": 4}'
    line = two.cards.measure("1", repo, report=bad)
    rows = rows_of(two)
    assert named(rows["complexity"].repo) == {"console": 4}
    assert rows["coverage"].repo is None and rows["debts"].repo is None and "illisible" not in line.text


@pytest.mark.parametrize("text", ["not json", "[1, 2]", '"x"', "", "{"])
def test_a_report_that_cannot_be_read_is_noted_and_leaves_the_metrics_absent(two, repo, text):
    line = two.cards.measure("1", repo, report=text)
    rows = rows_of(two)
    assert line.text.endswith("rapport illisible") and j.measurement(lines_of(two, 1)[0]).unreadable
    assert all(rows[m].card is None and rows[m].repo is None for m in ("coverage", "complexity", "debts"))
    assert rows["lines"].repo is not None  # what the core measures itself is still there


def test_the_same_tree_and_the_same_report_give_the_same_figures(two, repo):
    two.cards.measure("1", repo, report=REPORT)
    two.cards.measure("1", repo, report=REPORT)
    first, second = lines_of(two, 1)
    assert first.data == second.data and first.text == second.text


def test_a_measure_taken_without_a_report_keeps_none(two, repo):
    two.cards.measure("1", repo)
    m = j.measurement(lines_of(two, 1)[0])
    assert m.report == {} and not m.unreadable
