"""A card's measure (ADR 0072): a line `measured` of its journal, computed by Debussy from the tree the module Git reads, written for the
card of the session that asks and no other, told to no one. Through the interface, on an in-memory ledger and a real repository."""

import dataclasses
import json
import subprocess

import pytest

from conftest import tree_of
from debussy.card import TRACKABLE, Change, Measure, NewCard
from debussy.card import journal as j
from debussy.card import measure as ms
from debussy.card.model import CardEntry
from debussy.cycle import fold
from debussy.journal import Entry, Journal
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Mesure"

[[types]]
id = "work"
handler = "card-handler"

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
    return Caller("session", w.cards.get(str(card)).handler.id)


def test_a_card_is_measured_by_one_line_that_says_its_commit_its_figures_and_the_state_of_its_tree(two, repo):
    line = two.cards.write("1", Measure(tree_of(repo)), session_of(two, 1))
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
    two.cards.write("1", Measure(tree_of(repo)))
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
    two.cards.write("1", Measure(tree_of(repo)))
    two.cards.write("1", Measure(tree_of(repo)))
    first, second = lines_of(two, 1)
    assert first.data == second.data and first.text == second.text and first.id != second.id


def test_a_committed_tree_says_so(two, repo):
    subprocess.run(["git", "-C", str(repo), *IDENT, "commit", "-q", "-am", "work"], check=True, capture_output=True)
    assert two.cards.write("1", Measure(tree_of(repo))).text.endswith("(commité)")


def test_a_measure_changes_nothing_a_board_judges_a_card_on(two, repo):
    facts = fold(Journal(two.ledger).of("card:1"))
    state = two.cards.get("1").card.state
    two.cards.write("1", Measure(tree_of(repo)), session_of(two, 1))
    assert fold(Journal(two.ledger).of("card:1")) == facts and two.cards.get("1").card.state == state


def test_a_session_measures_its_own_card_alone(two, repo):
    mine = session_of(two, 1)
    with pytest.raises(DomainError) as e:
        two.cards.write("2", Measure(tree_of(repo)), mine)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "NOT_YOURS") and lines_of(two, 2) == []


def test_an_archived_card_is_not_measured(two, repo):
    two.cards.set("1", Change.archived())
    with pytest.raises(DomainError) as e:
        two.cards.write("1", Measure(tree_of(repo)))
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "ARCHIVED") and lines_of(two, 1) == []


def test_a_card_that_does_not_exist_is_not_found(two, repo):
    with pytest.raises(DomainError) as e:
        two.cards.write("9", Measure(tree_of(repo)))
    assert e.value.kind == Kind.NOT_FOUND


def write(repo, **files):
    """Write files of `n` lines each, named by their path with `__` for `/` and `_dot_` for `.`."""
    for name, n in files.items():
        path = repo / name.replace("__", "/").replace("_dot_", ".")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x\n" * n)


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *IDENT, *args], check=True, capture_output=True)


def test_the_concentration_of_a_kind_is_its_p95_at_the_nearest_rank_and_the_share_of_its_top_5_percent(two, repo):
    # source files: 1 (b.ts), 6 (a.py) and 18 of 7..24 lines: 20 files, the nearest rank of 95 % is the 19th (23), the top 5 % one file (24)
    write(repo, **{f"lib__f{i}_dot_py": i for i in range(7, 25)})
    git(repo, "add", "-A")  # a file not tracked is not counted
    two.cards.write("1", Measure(tree_of(repo)))
    m = j.measurement(lines_of(two, 1)[0])
    assert m.p95 == {"source": 23, "test": 2} and m.top5 == {"source": round(24 / 286, 2), "test": round(2 / 3, 2)}


def test_a_kind_with_no_file_has_no_concentration_rather_than_a_zero(two, repo):
    for path in ("tests/test_a.py", "web/b.test.ts"):
        git(repo, "rm", "-q", "-f", path)
    two.cards.write("1", Measure(tree_of(repo)))
    m = j.measurement(lines_of(two, 1)[0])
    assert "test" not in m.p95 and "test" not in m.top5 and "source" in m.p95
    rows = {r.metric: r for r in two.cards.get("1").measure.rows}
    assert [f.name for f in rows["concentration"].repo] == ["source_p95", "source_top5"]
    assert [f.name for f in rows["concentration"].card] == ["source_grown"]


def test_the_card_names_the_files_above_the_p95_of_their_kind_that_it_makes_grow(two, repo):
    # 40 source files (36 of 2 lines, b.ts 1, a.py 6, and two of 30): the 38th is a.py, p95 6; the two large ones are above it
    write(repo, **{f"lib__f{i}_dot_py": 2 for i in range(36)}, src__big_dot_py=30, src__shrink_dot_py=30, tests__test_t_dot_py=8)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "more")
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")  # the card starts here
    write(repo, src__big_dot_py=45, src__shrink_dot_py=25, tests__test_t_dot_py=10)  # a test of 10 lines: more than the source p95 of 6
    write(repo, src__a_dot_py=9)  # a.py grows too, but sits at the p95: not above it
    line = two.cards.write("1", Measure(tree_of(repo)), session_of(two, 1))
    m = j.measurement(lines_of(two, 1)[0])
    assert m.p95["source"] == 9  # shrink.py (25) is above it but loses lines, a.py (9) is at it
    assert line.text.endswith(" ; au-dessus du p95 et en croissance : src/big.py")
    rows = {r.metric: r for r in two.cards.get("1").measure.rows}
    assert rows["concentration"].files == ["src/big.py"] and {f.name: f.value for f in rows["concentration"].card} == {
        "source_grown": 1,
        "test_grown": 0,  # judged against the p95 of the tests (itself the largest): not named
    }


def test_a_measure_with_nothing_above_the_p95_says_no_file_in_its_text(two, repo):
    assert " ; " not in two.cards.write("1", Measure(tree_of(repo))).text


# ---- the report of named numbers (ADR 0072): the repository's step writes it, Card keeps it without reading any tool's format

REPORT = (
    '{"coverage.total": 98.4, "coverage.lines": 98.8, "coverage.branches": 96.4, "coverage.patch_covered": 9, "coverage.patch_total": 10,'
)
REPORT += ' "complexity.python": 22, "complexity.console": 15, "debts.lists": 92, "debts.escapes": 30, "made.up": 7}'


def rows_of(w, card=1):
    return {r.metric: r for r in w.cards.get(str(card)).measure.rows}


def named(figures):
    return {f.name: f.value for f in figures}


def test_a_report_gives_the_coverage_the_complexity_and_the_debts_of_the_measure(two, repo):
    line = two.cards.write("1", Measure(tree_of(repo), report=REPORT))
    rows = rows_of(two)
    assert named(rows["coverage"].repo) == {"total": 98.4, "lines": 98.8, "branches": 96.4}
    assert named(rows["coverage"].card) == {"patch_covered": 9, "patch_total": 10}
    assert named(rows["complexity"].repo) == {"python": 22, "console": 15}
    assert named(rows["debts"].repo) == {"lists": 92, "escapes": 30}
    assert rows["complexity"].card is None and rows["debts"].card is None  # their delta waits for a reference
    assert "rapport" not in line.text


def test_a_name_the_core_does_not_know_is_kept_in_the_line_and_shown_nowhere(two, repo):
    two.cards.write("1", Measure(tree_of(repo), report=REPORT))
    assert j.measurement(lines_of(two, 1)[0]).report["made.up"] == 7
    shown = {f.name for r in rows_of(two).values() for f in [*(r.card or []), *(r.repo or [])]}
    assert "made.up" not in shown and not any("made" in n for n in shown)


def test_a_metric_the_report_omits_is_absent_never_zero(two, repo):
    two.cards.write("1", Measure(tree_of(repo), report='{"complexity.python": 0}'))
    rows = rows_of(two)
    assert named(rows["complexity"].repo) == {"python": 0}  # a measured zero is a measure
    assert rows["coverage"].card is None and rows["coverage"].repo is None and rows["debts"].repo is None


def test_a_value_that_is_no_finite_number_is_ignored(two, repo):
    bad = '{"coverage.total": NaN, "coverage.lines": Infinity, "debts.lists": true, "debts.escapes": "30", "complexity.python": null, "complexity.console": 4}'
    line = two.cards.write("1", Measure(tree_of(repo), report=bad))
    rows = rows_of(two)
    assert named(rows["complexity"].repo) == {"console": 4}
    assert rows["coverage"].repo is None and rows["debts"].repo is None and "illisible" not in line.text


@pytest.mark.parametrize("text", ["not json", "[1, 2]", '"x"', "", "{"])
def test_a_report_that_cannot_be_read_is_noted_and_leaves_the_metrics_absent(two, repo, text):
    line = two.cards.write("1", Measure(tree_of(repo), report=text))
    rows = rows_of(two)
    assert line.text.endswith("rapport illisible") and j.measurement(lines_of(two, 1)[0]).unreadable
    assert all(rows[m].card is None and rows[m].repo is None for m in ("coverage", "complexity", "debts"))
    assert rows["lines"].repo is not None  # what the core measures itself is still there


def test_the_same_tree_and_the_same_report_give_the_same_figures(two, repo):
    two.cards.write("1", Measure(tree_of(repo), report=REPORT))
    two.cards.write("1", Measure(tree_of(repo), report=REPORT))
    first, second = lines_of(two, 1)
    assert first.data == second.data and first.text == second.text


def test_a_measure_taken_without_a_report_keeps_none(two, repo):
    two.cards.write("1", Measure(tree_of(repo)))
    m = j.measurement(lines_of(two, 1)[0])
    assert m.report == {} and not m.unreadable


def test_the_durations_and_the_test_counts_ride_on_the_tests_row_whatever_the_report(two, repo):
    two.cards.write(
        "1", Measure(tree_of(repo), report='{"tests.pytest": 3, "tests.slow": 1}', timings={"pytest": 7.0, "e2e": 323.04, "total": 330.04})
    )
    assert named(rows_of(two)["tests"].repo) == {"pytest": 3, "slow": 1, "time.total": 330.0, "time.e2e": 323.0, "time.pytest": 7.0}
    assert rows_of(two)["tests"].card is None


def test_a_card_says_how_its_last_measure_was_taken_and_none_before_the_first(two, repo):
    assert two.cards.get("1").measure is None  # the suite never passed whole in its session: nothing to trust yet
    two.cards.write("1", Measure(tree_of(repo), timings={"total": 5}))
    line, m = lines_of(two, 1)[-1], two.cards.get("1").measure
    assert (m.commit, m.at, m.report) == (line.data["commit"][:7], line.at, "none")  # the durations the CLI adds are no report
    assert m.dirty == (line.data.get("dirty") == "1") and m.based == bool(line.data.get("base"))
    two.cards.write("1", Measure(tree_of(repo), report="not json"))
    assert two.cards.get("1").measure.report == "unreadable"
    two.cards.write("1", Measure(tree_of(repo), report='{"tests.total": 10}'))
    assert two.cards.get("1").measure.report == "given"


def test_a_repository_that_counts_its_tests_and_its_complexity_once_says_each_total(two, repo):
    two.cards.write("1", Measure(tree_of(repo), report='{"tests.total": 10, "complexity.total": 4, "coverage.lines": 98.4}'))
    rows = rows_of(two)
    assert named(rows["tests"].repo) == {"total": 10} and named(rows["complexity"].repo) == {"total": 4}
    assert named(rows["coverage"].repo) == {"lines": 98.4}


def test_the_durations_are_kept_when_the_report_is_unreadable_and_absent_when_none_were_taken(two, repo):
    two.cards.write("1", Measure(tree_of(repo), report="not json", timings={"total": 5}))
    assert named(rows_of(two)["tests"].repo) == {"time.total": 5.0}
    two.cards.write("1", Measure(tree_of(repo)))
    assert rows_of(two)["tests"].repo is None  # a measure without durations shows none, never 0


def _line(**data):
    return Entry("card:1", "2026-01-01T00:00:00Z", Caller("session", "x"), "measured", data=data)


def test_a_line_without_p95_nor_top5_is_read_with_no_concentration():
    e = _line(
        commit="abc",
        base="main",
        dirty="0",
        files="[]",
        **{f"{k}_{w}": "0" for k in ("source", "test") for w in ("lines", "added", "removed")},
    )
    m = j.measurement(e)
    assert m.p95 == m.top5 == {}
    row = next(r for r in j.measure_rows(m) if r.metric == "concentration")
    assert row.card is None and row.repo is None
    point = j.quality("b", [(CardEntry(title="t", created_at="", id=1, state_at="2026-01-01T00:00:00Z"), e)], []).points[0]
    assert not [n for n in point.values if n.startswith("concentration.")]


@pytest.mark.parametrize("data", [{}, {"report": "{}"}])
def test_an_empty_line_is_read_with_every_field_at_its_default(data):
    m = j.measurement(_line(**data))
    assert (m.commit, m.base, m.dirty, m.files, m.p95, m.top5) == ("", "", False, (), {}, {})
    assert all(v == 0 for d in (m.lines, m.added, m.removed) for v in d.values())
    assert j.measure_rows(m)


def test_a_measure_has_eight_rows_structure_last(two, repo):
    two.cards.write("1", Measure(tree_of(repo)))
    assert [r.metric for r in two.cards.get("1").measure.rows][-2:] == ["debts", "structure"] and len(two.cards.get("1").measure.rows) == 8


def test_structure_shows_only_what_moved(two, repo):
    report = '{"structure.interface.card": 2, "structure.interface.board": 0, "structure.deps": 1, "structure.edges": 0, "structure.interface.agent": -1}'
    two.cards.write("1", Measure(tree_of(repo), report=report))
    assert named(rows_of(two)["structure"].card) == {"deps": 1, "interface.agent": -1, "interface.card": 2}
    assert list(named(rows_of(two)["structure"].card)) == ["deps", "interface.agent", "interface.card"]  # deps, edges, then each interface


def test_structure_unmoved_is_empty_and_without_report_absent(two, repo):
    two.cards.write("1", Measure(tree_of(repo), report='{"structure.deps": 0, "structure.edges": 0, "structure.interface.card": 0}'))
    assert rows_of(two)["structure"].card == []
    two.cards.write("1", Measure(tree_of(repo), report='{"debts.lists": 1}'))
    assert rows_of(two)["structure"].card is None


def test_structure_has_no_delta_against_the_reference(two, repo):
    two.cards.write("1", Measure(tree_of(repo), report='{"structure.deps": 1}'))
    row = rows_of(two)["structure"]
    assert row.repo is None and not any(f.name.endswith("_delta") for f in row.card or [])


# ---- { tested = true } (card 187, T4)

TESTED_BOARD = BOARD + '\n[[states]]\nid = "validation"\nwhen = { tested = true }\n'


def test_a_state_that_asks_tested_refuses_a_card_without_a_clean_measure_then_takes_it(world, repo):
    world.define("teste", TESTED_BOARD.replace("Mesure", "Teste"))
    world.cards.create(NewCard(title="Une", board="teste"))
    handler = session_of(world, 1)
    with pytest.raises(DomainError) as e:
        world.cards.set("1", Change.to_state("validation"), handler)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "CONDITION") and "des tests verts" in e.value.why
    world.cards.write("1", Measure(tree_of(repo)), handler)  # the tree is dirty: the measure proves nothing
    with pytest.raises(DomainError):
        world.cards.set("1", Change.to_state("validation"), handler)
    subprocess.run(["git", "-C", str(repo), *IDENT, "commit", "-qam", "work"], check=True)
    world.cards.write("1", Measure(tree_of(repo)), handler)
    assert world.cards.set("1", Change.to_state("validation"), handler).state == "validation"


def test_a_measure_keeps_the_suite_it_was_taken_by(two, repo):
    two.cards.write("1", Measure(tree_of(repo), suite="fast"))
    two.cards.write("2", Measure(tree_of(repo)))
    assert j.measurement(lines_of(two, 1)[0]).suite == "fast"
    assert j.measurement(lines_of(two, 2)[0]).suite == "full"  # the default: every step but the fast track
    assert two.cards.get("1").measure.suite == "fast" and two.cards.get("2").measure.suite == "full"


def test_a_line_written_before_the_suite_was_kept_reads_with_neither_suite_nor_reference():
    m = j.measurement(_line(commit="abc", base="main", dirty="1", files="[]"))
    assert (m.suite, m.reference) == ("", None)  # "": not recorded, nothing guessed
    view = j.card_measure(_line(commit="abc", base="main", dirty="1", files="[]"))
    assert (view.suite, view.reference, view.commit, view.dirty) == ("", None, "abc", True)
    assert [r.metric for r in view.rows] == ["lines", "concentration", "hotspots", "coverage", "tests", "complexity", "debts", "structure"]


def test_a_line_keeps_a_reference_written_empty_as_none_and_a_number_as_that_card():
    assert j.measurement(_line(suite="fast", reference="")).reference is None
    assert j.measurement(_line(suite="full", reference="238")).reference == 238


# ---- the headline figure of each metric (card 259, T3): what the card changed, one reading among value / zero / unchanged / absent


def _m(**kw) -> ms.Measure:
    base = {
        "commit": "abc",
        "dirty": False,
        "base": "main",
        "files": (),
        "lines": {"source": 10, "test": 5},
        "added": {"source": 0, "test": 0},
        "removed": {"source": 0, "test": 0},
        "suite": "full",
        "reference": 238,
    }
    return ms.Measure(**{**base, **kw})


def _read(m: ms.Measure) -> dict[str, tuple[ms.Number | None, str, str]]:
    return {k: (h.value, h.reads, h.why) for k, h in ms.heads(m).items()}


FULL = _m(
    files=(ms.Touched("src/big.py", "source", 99, 30, 5), ms.Touched("src/hot.py", "source", 9, 2, 0)),
    added={"source": 32, "test": 10},
    removed={"source": 5, "test": 2},
    p95={"source": 50, "test": 20},
    hot=(("src/hot.py", 4, 9), ("src/old.py", 3, 9)),
    report={
        "coverage.patch_covered": 9,
        "coverage.patch_total": 10,
        "tests.pytest": 1,
        "tests.console": 2,
        "complexity.python": 0,
        "debts.lists": 0,
        "structure.deps": 1,
        "structure.edges": 0,
        "structure.interface.card": 2,
    },
    deltas={
        "tests.pytest": 3,
        "tests.console": -1,
        "tests.e2e": 0,
        "complexity.python": 0,
        "complexity.console": 0,
        "debts.lists": 2,
        "debts.escapes": -1,
    },
)


def test_each_metric_heads_with_the_figure_of_what_the_card_changed():
    assert _read(FULL) == {
        "lines": (35, "value", ""),  # 32 + 10 added, 5 + 2 removed
        "concentration": (1, "value", ""),  # big.py is above the p95 of source and grows; hot.py is not above it
        "hotspots": (1, "value", ""),  # hot.py is touched, old.py is not
        "coverage": (90.0, "value", ""),
        "tests": (2, "value", ""),  # +3 -1 +0
        "complexity": (0, "unchanged", ""),
        "debts": (1, "value", ""),  # +2 -1
        "structure": (2, "value", ""),  # deps and interface.card moved, edges did not
    }
    assert list(ms.heads(FULL)) == list(ms.METRICS)


def test_the_coverage_of_the_patch_is_rounded_to_a_tenth():
    m = _m(report={"coverage.patch_covered": 2, "coverage.patch_total": 3})
    assert ms.heads(m)["coverage"].value == 66.7


def test_absent_unchanged_and_zero_read_as_three_different_words():
    m = _m(
        suite="fast",
        files=(ms.Touched("src/a.py", "source", 5, 1, 0),),
        added={"source": 1, "test": 0},
        p95={"source": 50},
        hot=(("src/x.py", 2, 9),),
        report={"complexity.python": 4, "complexity.console": 1},
        deltas={"complexity.python": 0, "complexity.console": 0},
    )
    read = _read(m)
    assert read["coverage"] == (None, "absent", "fast")
    assert read["complexity"] == (0, "unchanged", "")
    assert read["hotspots"] == (0, "zero", "")
    assert read["concentration"] == (0, "zero", "")


def test_a_zero_figure_reads_zero_for_what_is_counted_and_unchanged_for_what_is_a_gap():
    m = _m(p95={"source": 50}, hot=(("a", 1, 1),), report={"coverage.patch_covered": 0, "coverage.patch_total": 4, "structure.deps": 0})
    read = _read(m)
    assert read["lines"] == (0, "unchanged", "")
    assert read["coverage"] == (0, "zero", "")
    assert read["structure"] == (0, "unchanged", "")


def test_an_absent_head_says_why_when_the_measure_knows():
    both = {"coverage.patch_covered": 1, "coverage.patch_total": 1}
    fast = _read(_m(suite="fast"))
    assert fast["coverage"][1:] == ("absent", "fast")
    assert fast["tests"][1:] == ("absent", "")  # a reference exists: nothing was compared, the measure does not know why
    unreadable = _read(_m(suite="fast", unreadable=True))
    assert unreadable["coverage"][1:] == ("absent", "unreadable")  # unreadable beats fast
    assert unreadable["tests"][1:] == unreadable["structure"][1:] == ("absent", "unreadable")
    baseless = _read(_m(reference=None))
    assert (
        baseless["hotspots"][1:] == baseless["tests"][1:] == baseless["complexity"][1:] == baseless["debts"][1:] == ("absent", "baseless")
    )
    assert _read(_m(unreadable=True, reference=None))["tests"][1:] == ("absent", "unreadable")
    assert _read(_m(report={**both, "coverage.patch_total": 0}))["coverage"][1:] == ("absent", "no_patch")
    old = _read(_m(suite="", reference=None))  # a line written before the card 259 knows neither: nothing is guessed
    assert {k: old[k][1:] for k in ("coverage", "hotspots", "tests", "complexity", "debts", "structure", "concentration")} == dict.fromkeys(
        ("coverage", "hotspots", "tests", "complexity", "debts", "structure", "concentration"), ("absent", "")
    )


def test_a_head_is_never_zero_where_the_measure_gives_nothing():
    for m in (_m(), _m(suite="fast", unreadable=True), _m(suite="", reference=None)):
        for k, h in ms.heads(m).items():
            if h.reads == "absent":
                assert h.value is None, k
            else:
                assert h.value is not None, k


def test_a_card_measure_row_carries_its_head_its_reading_and_why_it_is_absent(two, repo):
    two.cards.write("1", Measure(tree_of(repo), suite="fast"))
    rows = rows_of(two)
    assert (rows["lines"].head, rows["lines"].reads, rows["lines"].why) == (2, "value", "")  # +3 source, -1 test
    assert (rows["coverage"].head, rows["coverage"].reads, rows["coverage"].why) == (None, "absent", "fast")
    assert named(rows["lines"].repo) and rows["lines"].card  # the card's and the repository's readings stay


def test_the_trackable_figures_are_cost_lead_stay_then_the_eight_metrics():
    assert TRACKABLE == (
        "cost",
        "lead",
        "stay",
        "lines",
        "concentration",
        "hotspots",
        "coverage",
        "tests",
        "complexity",
        "debts",
        "structure",
    )
    assert len(set(TRACKABLE)) == 11


def test_the_figure_of_a_card_is_its_headline_where_the_measure_gives_one():
    figures = ms.figures(FULL)
    assert figures == {k: h.value for k, h in ms.heads(FULL).items()}
    assert set(figures) == set(ms.METRICS)
    bare = ms.figures(_m(suite="fast"))
    assert "coverage" not in bare and bare["lines"] == 0  # absent is no figure, never 0


@pytest.mark.proves("309:C1")
def test_a_measure_keeps_the_proofs_of_its_own_card_alone(two, repo):
    report = '{"proof:1:C1:pytest:t.test_a": 1, "proof:2:C1:pytest:t.test_b": 1, "proof:1:C2:e2e:x.mjs": 0, "coverage.total": 90}'
    two.cards.write("1", Measure(tree_of(repo), report=report))
    kept = j.measurement(lines_of(two, 1)[0]).report
    assert kept == {"proof:1:C1:pytest:t.test_a": 1, "proof:1:C2:e2e:x.mjs": 0, "coverage.total": 90}  # the other card's name is gone
    rows = rows_of(two)
    assert named(rows["coverage"].repo) == {"total": 90} and not any(
        "proof" in f.name for r in rows.values() for f in [*(r.card or []), *(r.repo or [])]
    )



# ---- the structure of the branch, by brick (card 310, ADR 0072 D4 amended): a closed key of the report, kept whole or dropped whole

STRUCTURE = {
    "bricks": {"card": ["journal.py", "measure.py"]},
    "edges": {"added": [["cli", "card"]], "removed": [["card", "queue"]]},
    "names": {"added": [["card", "Card.contract"]], "removed": [["card", "Old"]]},
    "unmeasured": {"console": "console"},
}
EXPECTED = ms.Structure(
    unmeasured={"console": "console"},
    bricks={"card": ("journal.py", "measure.py")},
    edges=ms.Moved(added=(("cli", "card"),), removed=(("card", "queue"),)),
    names=ms.Moved(added=(("card", "Card.contract"),), removed=(("card", "Old"),)),
)


def test_a_report_keeps_a_well_formed_structure_beside_its_numbers(repo):
    m = ms.measure(tree_of(repo), report=json.dumps({"structure.edges": 1, "structure": STRUCTURE}))
    assert m.structure == EXPECTED and m.report == {"structure.edges": 1} and not m.unreadable


def _without(key):
    return {k: v for k, v in STRUCTURE.items() if k != key}


@pytest.mark.parametrize(
    "bad",
    [
        _without("names"),  # a family neither given nor said `tool`
        {**STRUCTURE, "unmeasured": {"console": "console", "names": "tool"}},  # given and `tool` at once
        {**STRUCTURE, "extra": 1},  # an unknown key
        {**STRUCTURE, "unmeasured": {"console": "because"}},  # a reason outside the vocabulary
        {**STRUCTURE, "edges": {"added": [["a", "b", "c"]], "removed": []}},  # a triple
        {**STRUCTURE, "edges": {"added": []}},  # a missing side
        {**STRUCTURE, "bricks": {"card": "measure.py"}},  # files that are no list
        {k: v for k, v in STRUCTURE.items() if k != "unmeasured"},  # no `unmeasured`
        3,
    ],
)
def test_a_malformed_structure_is_dropped_whole_and_the_report_stays_readable(repo, bad):
    m = ms.measure(tree_of(repo), report=json.dumps({"structure.edges": 1, "structure": bad}))
    assert m.structure is None and m.report == {"structure.edges": 1} and not m.unreadable


def test_a_family_the_tool_could_not_measure_is_said_so_and_given_no_list(repo):
    given = {"bricks": STRUCTURE["bricks"], "edges": STRUCTURE["edges"], "unmeasured": {"console": "console", "names": "tool"}}
    m = ms.measure(tree_of(repo), report=json.dumps({"structure": given}))
    assert m.structure == ms.Structure({"console": "console", "names": "tool"}, EXPECTED.bricks, EXPECTED.edges, None)


def test_the_measured_line_keeps_the_structure_and_reads_it_back(repo):
    for structure in (EXPECTED, ms.Structure({"console": "console", "names": "tool"}, {}, ms.Moved(), None)):
        m = dataclasses.replace(ms.measure(tree_of(repo)), structure=structure)
        assert j.measurement(j.measured(1, "2026-01-01T00:00:00Z", Caller("session", "x"), m, "work")).structure == structure


def test_a_line_written_before_card_310_has_no_structure():
    assert j.measurement(_line(commit="abc", base="main", files="[]")).structure is None


def test_structure_changes_no_head_no_row_and_no_text(repo):
    plain = ms.measure(tree_of(repo), report='{"structure.edges": 1}')
    rich = ms.measure(tree_of(repo), report=json.dumps({"structure.edges": 1, "structure": STRUCTURE}))
    assert rich.structure and ms.heads(rich) == ms.heads(plain) and ms.said(rich) == ms.said(plain)
    assert j.measure_rows(rich) == j.measure_rows(plain) and rich.report == plain.report
