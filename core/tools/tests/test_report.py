"""`tools/report.py`: the named numbers of Debussy's repository (ADR 0072), computed from what the tools say, which a runner injected here
plays. The script is a step of the repository, not a package: it is loaded from its file."""

import ast
import importlib.util
import json
import sys
from pathlib import Path

import pytest

CORE = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("debussy_report", CORE / "tools" / "report.py")
assert spec and spec.loader
rp = importlib.util.module_from_spec(spec)
sys.modules["debussy_report"] = rp
spec.loader.exec_module(rp)

COVERAGE = {
    "totals": {"percent_covered": 90.0, "covered_lines": 8, "num_statements": 10, "covered_branches": 1, "num_branches": 2},
    "files": {
        "src/a.py": {"executed_lines": [1, 2, 3], "missing_lines": [4, 5]},
        f"{CORE}/src/new.py": {"executed_lines": [1], "missing_lines": []},  # a path may be absolute
    },
}
DIFF = """diff --git a/src/a.py b/src/a.py
--- a/src/a.py
+++ b/src/a.py
@@ -1,0 +2,3 @@
+x
+y
+z
@@ -9 +5 @@
+w
diff --git a/gone.py b/gone.py
--- a/gone.py
+++ /dev/null
@@ -1,2 +0,0 @@
-a
-b
diff --git a/src/new.py b/src/new.py
--- /dev/null
+++ b/src/new.py
@@ -0,0 +1 @@
+n
"""


def says(table):
    """A runner that answers by the first word of the command that matches a key of `table`."""

    def runner(argv, cwd):
        for key, out in table.items():
            if key in " ".join(argv):
                if isinstance(out, Exception):
                    raise out
                return out
        raise FileNotFoundError(argv[0])

    return runner


def test_coverage_is_the_totals_the_tests_left_in_percent():
    assert rp.coverage_figures(COVERAGE) == {"coverage.total": 90.0, "coverage.lines": 80.0, "coverage.branches": 50.0}


def test_added_lines_are_those_a_zero_context_diff_adds_to_a_file_still_there():
    assert rp.added_lines(DIFF) == {"src/a.py": {2, 3, 4, 5}, "src/new.py": {1}}  # a file removed adds none


def test_the_patch_is_the_added_statements_and_those_the_tests_ran():
    runner = says({"merge-base": "abc\n", "git diff": DIFF})
    # a.py: lines 2-5 added; 2, 3 ran, 4, 5 are statements the tests missed; new.py's line 1 ran
    assert rp.patch_figures(runner, CORE, COVERAGE) == {"coverage.patch_covered": 3, "coverage.patch_total": 5}


def test_without_a_merge_base_there_is_no_patch_to_measure():
    with pytest.raises(RuntimeError):
        rp.patch_figures(says({"merge-base": "\n"}), CORE, COVERAGE)


def test_complexity_counts_the_functions_above_the_limit_in_each_tool_output():
    ruff = json.dumps([{"code": "C901"}, {"code": "C901"}])
    eslint = json.dumps([{"messages": [{"ruleId": "complexity"}, {"ruleId": "other"}]}, {"messages": [{"ruleId": "complexity"}]}])
    assert rp.complexity_python(says({"ruff": ruff}), CORE) == {"complexity.python": 2}
    assert rp.complexity_console(says({"eslint": eslint}), CORE) == {"complexity.console": 2}
    assert rp.complexity_python(says({"ruff": "[]"}), CORE) == {"complexity.python": 0}  # none above the limit is a measure: 0


def test_a_literal_counts_its_entries_whatever_its_shape():
    count = lambda text: rp.entries(rp.ast.parse(text).body[0].value)  # noqa: E731
    assert count("x = {'a': 1, 'b': 2}") == 2
    assert count("x = {'a': {1, 2}, 'b': {3}}") == 3  # a dict of sets: its members
    assert count("x = frozenset({1, 2, 3})") == 3
    assert count("x = set()") == 0 and count("x = [1, 2]") == 2


def test_the_lists_that_only_shrink_are_all_found_in_the_repository():
    assert rp.debts_lists(CORE)["debts.lists"] > 0  # one renamed or removed raises here: change LISTS in the script


def test_a_named_list_that_disappears_fails(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_architecture.py").write_text("FOR_TESTS = {'a': {1}}\nFOR_TESTS['b'] = {2, 3}\n")
    (tmp_path / "tests" / "test_polled.py").write_text("TOUCHING = {'x': 'why'}\n")
    with pytest.raises(LookupError, match="VERBS_FOR_TESTS"):
        rp.debts_lists(tmp_path)


def test_the_lists_count_what_was_added_to_them_after(tmp_path, monkeypatch):
    monkeypatch.setattr(rp, "LISTS", {"t.py": ("A", "B")})
    (tmp_path / "t.py").write_text("A = {'a': {1}}\nA['b'] = {2, 3}\nB: set[str] = {'x'}\n")
    assert rp.debts_lists(tmp_path) == {"debts.lists": 4}


def test_an_escape_hatch_is_a_line_of_a_tracked_file_that_holds_one(tmp_path):
    (tmp_path / "a.py").write_text("x = 1  # no" + "qa\ny = 2  # type: " + "ignore  # no" + "qa\nz = 3\n")  # two lines, not three escapes
    (tmp_path / "b.ts").write_text("// @ts-expect-" + "error\n")
    (tmp_path / "c.md").write_text("# no" + "qa\n")  # not a source
    runner = says({"ls-files": "a.py\0b.ts\0c.md\0gone.py\0"})
    assert rp.debts_escapes(runner, tmp_path) == {"debts.escapes": 3}


def test_a_number_that_cannot_be_computed_is_left_out_and_said_never_zero(tmp_path, monkeypatch):
    monkeypatch.setattr(rp, "LISTS", {"t.py": ("A",)})
    (tmp_path / "t.py").write_text("A = {1}\n")
    said: list[str] = []
    runner = says({"ruff": "[]", "ls-files": ""})  # no coverage data, no eslint, no merge-base
    found = rp.report(runner, tmp_path, said.append)
    assert found == {"complexity.python": 0, "debts.lists": 1, "debts.escapes": 0}
    assert any("coverage" in s for s in said) and any("console complexity" in s for s in said)
    assert "patch" not in " ".join(said)  # the patch is attempted only when there is a coverage to read it in


def test_main_writes_the_report_where_it_is_told(tmp_path, monkeypatch):
    monkeypatch.setattr(rp, "report", lambda runner, core, fast=False: {"debts.lists": 3})
    out = tmp_path / "sub" / "r.json"
    assert rp.main([str(out)]) == 0 and json.loads(out.read_text()) == {"debts.lists": 3}


def junit(*cases):
    """A JUnit file of (name, seconds, skipped) cases, as pytest and `node --test` write them (the latter in no suite)."""
    body = "".join(f'<testcase name="{n}" time="{t}">{"<skipped/>" if skipped else ""}</testcase>' for n, t, skipped in cases)
    return f"<testsuites><testsuite>{body}</testsuite></testsuites>"


def test_a_junit_file_counts_each_test_it_ran_a_parametrized_one_each_and_a_skipped_none():
    text = junit(("test_a[1]", 0.1, False), ("test_a[2]", 0.1, False), ("test_b", 2.5, False), ("test_c", 9, True))
    assert rp.junit_cases(text) == [0.1, 0.1, 2.5]


def write_junit(core, name, *cases):
    path = core / rp.JUNIT[name]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(junit(*cases))


def test_the_tests_are_counted_by_suite_and_those_above_a_second_are_slow(tmp_path):
    write_junit(tmp_path, "pytest", ("a", 0.2, False), ("b", 1.0, False), ("c", 1.01, False))  # exactly a second is not slow
    write_junit(tmp_path, "console", ("a", 4, False), ("b", 0.0, True))
    write_junit(tmp_path, "e2e", ("a", 30, False))
    assert rp.junit_figures(tmp_path, print) == {"tests.pytest": 3, "tests.console": 1, "tests.e2e": 1, "tests.slow": 3}


def test_a_suite_with_no_file_is_left_out_and_said_and_with_none_there_is_no_slow_count(tmp_path):
    said: list[str] = []
    assert rp.junit_figures(tmp_path, said.append) == {}
    assert len(said) == 3
    write_junit(tmp_path, "e2e", ("a", 5, False))
    (tmp_path / rp.JUNIT["console"]).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / rp.JUNIT["console"]).write_text("<not xml")  # unreadable is left out like a missing one
    assert rp.junit_figures(tmp_path, said.append) == {"tests.e2e": 1, "tests.slow": 1}


def test_the_report_holds_the_tests_beside_the_other_numbers(tmp_path, monkeypatch):
    monkeypatch.setattr(rp, "LISTS", {})
    write_junit(tmp_path, "pytest", ("a", 2, False))
    found = rp.report(says({"ruff": "[]", "ls-files": ""}), tmp_path, lambda s: None)
    assert found["tests.pytest"] == 1 and found["tests.slow"] == 1


# --- the fast report: what the fast track can say (no coverage, no ESLint, no e2e), whatever an earlier full suite left behind


def refusing(table):
    """A runner that fails the test when asked for coverage or ESLint, and answers the rest by `table`."""
    answer = says(table)

    def runner(argv, cwd):
        assert "eslint" not in argv and "coverage" not in " ".join(argv), argv
        return answer(argv, cwd)

    return runner


def test_the_fast_report_reads_no_coverage_nor_eslint_nor_e2e_even_when_their_files_are_there(tmp_path, monkeypatch):
    monkeypatch.setattr(rp, "LISTS", {})
    monkeypatch.setattr(rp, "structure_figures", lambda runner, core, say: {})
    for suite, n in (("pytest", 1), ("console", 1), ("e2e", 5)):
        write_junit(tmp_path, suite, *[("t", 0.1, False)] * n)
    (tmp_path / ".venv").mkdir(exist_ok=True)
    (tmp_path / ".venv" / ".coverage").write_text("left by a full suite")
    said: list[str] = []
    found = rp.report(refusing({"ruff": "[]", "ls-files": "", "hash-object": "E", "numstat": ""}), tmp_path, said.append, fast=True)
    assert not any(k.startswith("coverage.") or k in ("complexity.console", "tests.e2e") for k in found)
    assert said == []  # what a fast report leaves out is not a failure


def test_the_fast_report_holds_the_tests_complexity_and_debts(tmp_path, monkeypatch):
    monkeypatch.setattr(rp, "LISTS", {"t.py": ("A",)})
    (tmp_path / "t.py").write_text("A = {1, 2}\n")
    write_junit(tmp_path, "pytest", ("a", 2, False), ("b", 0.1, False))
    write_junit(tmp_path, "console", ("c", 0.1, False))
    write_junit(tmp_path, "e2e", ("e", 9, False))  # a slow one that the fast report does not count
    monkeypatch.setattr(rp, "structure_figures", lambda runner, core, say: {})
    found = rp.report(refusing({"ruff": "[]", "ls-files": ""}), tmp_path, lambda s: None, fast=True)
    assert found == {
        "tests.pytest": 2,
        "tests.console": 1,
        "tests.slow": 1,
        "complexity.python": 0,
        "debts.lists": 2,
        "debts.escapes": 0,
    }


def test_main_takes_fast_before_the_file(tmp_path, monkeypatch):
    seen: list[bool] = []

    def fake(runner, core, say=None, fast=False):
        seen.append(fast)
        return {"debts.lists": 3}

    monkeypatch.setattr(rp, "report", fake)
    out = tmp_path / "r.json"
    assert rp.main(["--fast", str(out)]) == 0 and json.loads(out.read_text()) == {"debts.lists": 3} and seen == [True]
    assert rp.main([str(out)]) == 0 and seen == [True, False]


# --- structure: what the branch moved of the repository's shape, against its merge-base


ARCH = "INTERFACE = {\n    'card': (10, 5),  # a comment\n    'board': (3, 2),\n}\n"
# What the architecture test of the repository has that the report loads (ARCH_FUNCTIONS), in miniature: the packages of the domain, the
# names of their `__all__` and the public methods of the classes they export.
FUNCTIONS = """
import ast
from pathlib import Path
DOMAIN = Path(__file__).resolve().parents[1] / "domain" / "debussy"
def interfaces():
    return sorted(p.name for p in DOMAIN.iterdir() if p.is_dir())
def _body(m):
    return ast.parse((DOMAIN / m / "__init__.py").read_text()).body
def exported(m):
    found = [n.value for n in _body(m) if isinstance(n, ast.Assign) and n.targets[0].id == "__all__"]
    return [e.value for e in found[0].elts] if found else []
def verbs(m):
    return [f"{c.name}.{f.name}" for c in _body(m) if isinstance(c, ast.ClassDef) and c.name in exported(m)
            for f in c.body if isinstance(f, ast.FunctionDef) and not f.name.startswith("_")]
"""


def tree(root, *, arch=ARCH + FUNCTIONS, deps=("a>=1",), console=None, modules=("card", "queue"), imports=()):
    """A repository's tree in miniature: core/{domain,cli,gateway}, the architecture test, manifests and the packages of `modules`."""
    (root / "core/tests").mkdir(parents=True)
    (root / "core/tests/test_architecture.py").write_text(arch)
    for folder, name in (("", "debussy-core"), ("domain", "debussy"), ("cli", "debussy-cli"), ("gateway", "debussy-gateway")):
        (root / "core" / folder).mkdir(exist_ok=True)
        d = list(deps) if folder == "" else ["debussy", "Foo_Bar>=2"]
        (root / "core" / folder / "pyproject.toml").write_text(
            f'[project]\nname = "{name}"\ndependencies = {json.dumps(d)}\n[dependency-groups]\ndev = ["pytest", {{include-group = "x"}}]\n'
        )
    (root / "core/console").mkdir()
    (root / "core/console/package.json").write_text(
        json.dumps(console or {"dependencies": {"nuxt": "1"}, "devDependencies": {"vitest": "1"}})
    )
    for pkg, parent in (("debussy", "domain"), ("debussy_cli", "cli"), ("debussy_gateway", "gateway")):
        (root / "core" / parent / pkg).mkdir()
        (root / "core" / parent / pkg / "__init__.py").write_text("")
    for m in modules:
        (root / "core/domain/debussy" / m).mkdir()
        body = "".join(f"from debussy import {b}\n" for a, b in imports if a == m)
        (root / "core/domain/debussy" / m / "__init__.py").write_text(body)
    return root


def test_the_interface_of_a_module_is_the_sum_of_its_pinned_counts():
    assert rp.interface_sums(ARCH) == {"card": 15, "board": 5}


def test_the_dependencies_are_the_distinct_direct_names_of_every_manifest_but_the_workspaces_own(tmp_path):
    root = tree(tmp_path)
    (root / "extensions/x").mkdir(parents=True)
    (root / "extensions/x/pyproject.toml").write_text('[project]\nname = "ext"\ndependencies = ["debussy", "foo.bar", "Zed"]\n')
    # a, foo-bar (one name whatever its spelling), pytest, zed, and the console's two; the workspace's own are not counted
    assert rp.dependency_names(root) == {"a", "foo-bar", "pytest", "zed", "npm:nuxt", "npm:vitest"}


def test_an_edge_is_a_pair_of_modules_one_imports_the_other_and_none_within_a_module(tmp_path):
    root = tree(tmp_path, imports=(("card", "queue"),))
    (root / "core/domain/debussy/card/inner.py").write_text("from debussy.card import x\n")  # within a module: no edge
    (root / "core/cli/debussy_cli/app.py").write_text("import debussy.queue\n")
    assert rp.edge_count(rp.run, root) == 2  # card -> queue, debussy_cli -> queue


def test_structure_is_the_move_against_the_merge_base_zeros_included(tmp_path):
    old = tree(tmp_path / "old", arch=ARCH, deps=("a",))
    new = tree(
        tmp_path / "new",
        arch="INTERFACE = {'card': (12, 5), 'board': (3, 2), 'queue': (1, 1)}\n",
        deps=("a", "b"),
        imports=(("card", "queue"),),
    )
    assert rp.structure_move(rp.run, new, old, print) == {
        "structure.deps": 1,
        "structure.edges": 1,
        "structure.interface.board": 0,
        "structure.interface.card": 2,
        "structure.interface.queue": 2,
    }


def git(cwd, *argv):
    import subprocess

    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *argv], cwd=cwd, check=True, capture_output=True)


def test_the_base_tree_is_the_merge_base_exported_and_structure_reads_both(tmp_path):
    root = tree(tmp_path)
    git(root, "init", "-q")
    git(root, "add", ".")
    git(root, "commit", "-qm", "base")
    git(root, "update-ref", "refs/remotes/origin/HEAD", "HEAD")
    (root / "core/tests/test_architecture.py").write_text(ARCH.replace("(10, 5)", "(12, 5)"))
    git(root, "commit", "-qam", "more")
    found = rp.structure_figures(rp.run, root / "core", print)
    assert found["structure.interface.card"] == 2 and found["structure.deps"] == 0 and found["structure.edges"] == 0


def test_without_a_merge_base_structure_is_left_out_and_said(tmp_path, monkeypatch):
    monkeypatch.setattr(rp, "LISTS", {})
    said: list[str] = []
    found = rp.report(says({"ruff": "[]", "ls-files": "", "merge-base": ""}), tmp_path, said.append)
    assert not any(k.startswith("structure.") for k in found)
    assert any("structure" in s for s in said)
    assert "structure" not in found


def test_the_fast_report_holds_structure(tmp_path, monkeypatch):
    monkeypatch.setattr(rp, "LISTS", {})
    monkeypatch.setattr(rp, "structure_figures", lambda runner, core, say: {"structure.deps": 1})
    found = rp.report(refusing({"ruff": "[]", "ls-files": ""}), tmp_path, lambda s: None, fast=True)
    assert found["structure.deps"] == 1


# --- structure by brick (card 310): the edges, the interface names and the files the branch moved, in the closed key `structure`


def set_up(tmp_path, before=None, after=None, first=None):
    """A repository whose tree is committed as `before` says (the keywords of `tree`) and `first` changes, `origin/HEAD` on that commit,
    then changed by `after` (uncommitted): the tree measured is the working tree. Returns the root."""
    root = tree(tmp_path, **(before or {}))
    if first:
        first(root)
    git(root, "init", "-q")
    git(root, "add", ".")
    git(root, "commit", "-qm", "base")
    git(root, "update-ref", "refs/remotes/origin/HEAD", "HEAD")
    if after:
        after(root)
    return root


def card_init(root, text):
    (root / "core/domain/debussy/card/__init__.py").write_text(text)


def structure_of(root, said=None):
    return rp.structure_figures(rp.run, root / "core", said.append if said is not None else print)["structure"]


def test_the_edges_added_and_removed_are_the_pairs_one_tree_has_and_the_other_not(tmp_path):
    def after(root):
        card_init(root, "")
        (root / "core/domain/debussy/queue/__init__.py").write_text("from debussy import card\n")
        (root / "core/cli/debussy_cli/app.py").write_text("import debussy.card\n")

    root = set_up(tmp_path, {"imports": (("card", "queue"),)}, after)
    found = rp.structure_figures(rp.run, root / "core", print)
    edges = found["structure"]["edges"]
    assert edges == {"added": [["cli", "card"], ["queue", "card"]], "removed": [["card", "queue"]]}  # `cli`, not `debussy_cli`
    assert found["structure.edges"] == len(edges["added"]) - len(edges["removed"]) == 1


def test_the_names_added_and_removed_are_qualified_by_their_brick(tmp_path):
    def before(root):
        card_init(root, '__all__ = ["Card", "Old"]\nclass Card:\n    def a(self): ...\nclass Old: ...\n')

    def after(root):
        card_init(root, '__all__ = ["Card", "New"]\nclass Card:\n    def a(self): ...\n    def contract(self): ...\nclass New: ...\n')

    root = set_up(tmp_path, first=before, after=after)
    assert structure_of(root)["names"] == {"added": [["card", "Card.contract"], ["card", "New"]], "removed": [["card", "Old"]]}


def test_the_files_of_each_brick_are_those_the_diff_touches_uncommitted_included(tmp_path):
    def touch(root, *names):
        for n in names:
            (root / n).parent.mkdir(parents=True, exist_ok=True)
            (root / n).write_text("x = 1\n")

    root = set_up(tmp_path)
    touch(root, "core/domain/debussy/card/journal.py", "core/domain/debussy/build.py", "core/domain/tests/test_x.py", "docs/a.md")
    git(root, "add", ".")
    git(root, "commit", "-qm", "committed")
    touch(root, "core/cli/debussy_cli/app.py", "core/tools/report.py")  # not committed
    git(root, "update-ref", "refs/remotes/origin/HEAD", "HEAD~1")
    # `git diff` sees tracked files only: `-N` makes the uncommitted ones count (a file not tracked is not in `bricks`)
    git(root, "add", "-N", "core/cli/debussy_cli/app.py", "core/tools/report.py")
    assert structure_of(root)["bricks"] == {"build": ["build.py"], "card": ["journal.py"], "cli": ["app.py"]}


def test_the_console_is_unmeasured_even_when_the_card_touches_its_layer(tmp_path):
    def after(root):
        (root / "core/console/layers/card").mkdir(parents=True)
        (root / "core/console/layers/card/x.ts").write_text("export {}\n")
        git(root, "add", "-N", "core/console/layers/card/x.ts")

    found = structure_of(set_up(tmp_path, after=after))
    assert found["unmeasured"] == {"console": "console"} and "console" not in found["bricks"]


def test_a_base_whose_import_breaks_leaves_names_to_tool_and_keeps_the_edges(tmp_path):
    root = set_up(tmp_path, {"arch": ARCH + FUNCTIONS + "raise RuntimeError('broken base')\n"})
    (root / "core/tests/test_architecture.py").write_text(ARCH + FUNCTIONS)
    said: list[str] = []
    found = structure_of(root, said)
    assert found["unmeasured"] == {"console": "console", "names": "tool"} and "names" not in found
    assert "edges" in found and "bricks" in found
    assert any("names" in s for s in said)


def test_without_grimp_the_edges_are_tool_and_the_rest_measured():
    broken = {"edges": None, "names": [["card", "Card"]], "errors": {"edges": "ModuleNotFoundError('grimp')"}}
    said: list[str] = []
    found = rp.structure_detail(
        says({"git diff": "core/domain/debussy/card/a.py\n"}), Path("."), (broken, {**broken, "names": []}), "abc", said.append
    )
    assert found["unmeasured"] == {"console": "console", "edges": "tool"} and "edges" not in found
    assert found["names"] == {"added": [["card", "Card"]], "removed": []} and found["bricks"] == {"card": ["a.py"]}
    assert any("edges" in s for s in said)


def test_the_architecture_test_of_the_repository_has_what_the_shape_loads():
    defined = {n.name for n in ast.parse((CORE / "tests/test_architecture.py").read_text()).body if isinstance(n, ast.FunctionDef)}
    assert set(rp.ARCH_FUNCTIONS) <= defined


def test_the_structure_the_report_writes_is_one_the_core_keeps(tmp_path):
    from debussy.card import measure

    def after(root):
        card_init(root, '__all__ = ["Card"]\nclass Card:\n    def a(self): ...\n')

    root = set_up(tmp_path, after=after)
    found = rp.structure_figures(rp.run, root / "core", print)
    _, unreadable, structure = measure.read_report(json.dumps(found))
    assert not unreadable and structure is not None
    assert structure.names is not None and structure.names.added == (("card", "Card"), ("card", "Card.a"))
    assert structure.unmeasured == {"console": "console"} and structure.edges is not None and structure.bricks is not None


def test_a_shape_that_dies_loses_its_two_families_and_nothing_else(tmp_path):
    root = set_up(tmp_path)

    def runner(argv, cwd):
        return "" if "-I" in argv else rp.run(argv, cwd)  # the script of each tree gives no JSON

    said: list[str] = []
    found = rp.structure_figures(runner, root / "core", said.append)
    assert found["structure.interface.card"] == 0 and found["structure.deps"] == 0 and "structure.edges" not in found
    assert found["structure"]["unmeasured"] == {"console": "console", "edges": "tool", "names": "tool"} and "bricks" in found["structure"]
    assert any("edges" in s for s in said)


def test_an_architecture_test_that_exits_leaves_the_edges_measured(tmp_path):
    root = set_up(tmp_path, {"arch": ARCH + FUNCTIONS + "raise SystemExit('no')\n"})
    found = rp.structure_figures(rp.run, root / "core", print)
    assert found["structure"]["unmeasured"] == {"console": "console", "names": "tool"} and "edges" in found["structure"]
    assert found["structure.edges"] == 0


# --- the proofs of a criterion: a test that declares `<card>:Cn` is a name of the report, `proof:<card>:Cn:<suite>:<test>` (ADR 0072 D1, card 309)


def pytest_case(name, classname, *proves, skipped=False):
    props = "".join(f'<property name="proves" value="{p}"/>' for p in proves)
    return f'<testcase classname="{classname}" name="{name}" time="0.1"><properties>{props}</properties>{"<skipped/>" if skipped else ""}</testcase>'


def raw_junit(*cases):
    return f"<testsuites><testsuite>{''.join(cases)}</testsuite></testsuites>"


@pytest.mark.proves("309:C1")
def test_a_passing_declared_test_is_a_proof_name(tmp_path):
    path = tmp_path / rp.JUNIT["pytest"]
    path.parent.mkdir(parents=True)
    path.write_text(
        raw_junit(
            pytest_case("test_a", "tests.test_x", "309:C1", "309:C2"),  # one test, two criteria
            pytest_case("test_skipped", "tests.test_x", "309:C1", skipped=True),  # a skipped test proves nothing
            pytest_case("test_plain", "tests.test_x"),
        )
    )
    node = tmp_path / rp.JUNIT["console"]
    node.parent.mkdir(parents=True)
    node.write_text(raw_junit('<testcase name="309:C2 a box opens" time="0.1"/>', '<testcase name="a plain test" time="0.1"/>'))
    found = rp.proof_figures(tmp_path, print, ("pytest", "console"))
    assert found == {
        "proof:309:C1:pytest:tests.test_x.test_a": 1,
        "proof:309:C2:pytest:tests.test_x.test_a": 1,
        "proof:309:C2:console:309:C2 a box opens": 1,
    }


@pytest.mark.proves("309:C1")
def test_in_the_fast_track_a_declaration_not_run_is_said_not_measured(tmp_path):
    e2e = tmp_path / "console" / "e2e"
    e2e.mkdir(parents=True)
    (e2e / "contract.e2e.test.mjs").write_text(
        'test("309:C3 a contested box opens the review", async () => {});\ntest("no declaration", () => {});\n'
    )
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_slow.py").write_text(
        'import pytest\n\n@pytest.mark.slow\n@pytest.mark.proves("309:C1", "309:C2")\ndef test_waits():\n    pass\n\n'
        '@pytest.mark.proves("309:C1")\ndef test_ran():\n    pass\n'
    )
    path = tmp_path / rp.JUNIT["pytest"]
    path.parent.mkdir(parents=True)
    path.write_text(raw_junit(pytest_case("test_ran", "tests.test_slow", "309:C1")))
    found = rp.proof_figures(tmp_path, print, ("pytest", "console"))
    assert found == {
        "proof:309:C1:pytest:tests.test_slow.test_ran": 1,
        "proof:309:C1:pytest:tests/test_slow.py": 0,
        "proof:309:C2:pytest:tests/test_slow.py": 0,
        "proof:309:C3:e2e:console/e2e/contract.e2e.test.mjs": 0,
    }


@pytest.mark.proves("309:C1")
def test_the_report_holds_the_proofs_beside_the_other_numbers(tmp_path, monkeypatch):
    monkeypatch.setattr(rp, "LISTS", {})
    path = tmp_path / rp.JUNIT["pytest"]
    path.parent.mkdir(parents=True)
    path.write_text(raw_junit(pytest_case("test_a", "t", "309:C1")))
    found = rp.report(says({"ruff": "[]", "ls-files": ""}), tmp_path, lambda s: None)
    assert found["proof:309:C1:pytest:t.test_a"] == 1


@pytest.mark.proves("309:C1")
def test_the_proves_marker_lands_in_the_junit(pytester):
    pytester.makeini("[pytest]\nmarkers = proves(*criteria): the criteria a test proves\n")
    pytester.makepyfile(
        test_m='import pytest\n\n@pytest.mark.proves("309:C1", "309:C4")\ndef test_a():\n    pass\n\ndef test_b():\n    pass\n'
    )
    pytester.runpytest("-p", "proves_plugin", "--junitxml=out.xml")
    cases = rp.ET.fromstring((pytester.path / "out.xml").read_text()).iter("testcase")
    props = {c.get("name"): [p.get("value") for p in c.iter("property") if p.get("name") == "proves"] for c in cases}
    assert props == {"test_a": ["309:C1", "309:C4"], "test_b": []}


@pytest.mark.proves("309:C1")
def test_a_node_test_declaring_several_criteria_proves_each_of_them(tmp_path):
    node = tmp_path / rp.JUNIT["console"]
    node.parent.mkdir(parents=True)
    node.write_text(raw_junit('<testcase name="309:C1, 309:C2 opens the review" time="0.1"/>'))
    found = rp.proof_figures(tmp_path, print, ("console",))
    assert found == {"proof:309:C1:console:309:C1, 309:C2 opens the review": 1, "proof:309:C2:console:309:C1, 309:C2 opens the review": 1}
    unit = tmp_path / "console" / "a.test.ts"
    unit.write_text('test("309:C1, 309:C3 reads both", () => {});\n')
    assert rp.declarations(unit.read_text(), "console") == [
        ("309", "1", "309:C1, 309:C3 reads both"),
        ("309", "3", "309:C1, 309:C3 reads both"),
    ]


@pytest.mark.proves("309:C1")
def test_a_declared_test_is_not_taken_for_run_by_a_namesake_of_another_file(tmp_path):
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_a.py").write_text('import pytest\n\n@pytest.mark.slow\n@pytest.mark.proves("309:C1")\ndef test_waits():\n    pass\n')
    (tests / "test_b.py").write_text("def test_waits():\n    pass\n")
    path = tmp_path / rp.JUNIT["pytest"]
    path.parent.mkdir(parents=True)
    path.write_text(raw_junit(pytest_case("test_waits", "tests.test_b")))  # the namesake ran, the declared one did not
    found = rp.proof_figures(tmp_path, print, ("pytest",))
    assert found == {"proof:309:C1:pytest:tests/test_a.py": 0}


@pytest.mark.proves("309:C1")
def test_a_declared_method_of_a_class_that_ran_is_found_by_its_file(tmp_path):
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_a.py").write_text(
        'import pytest\n\nclass TestX:\n    @pytest.mark.proves("309:C1")\n    def test_m(self):\n        pass\n'
    )
    path = tmp_path / rp.JUNIT["pytest"]
    path.parent.mkdir(parents=True)
    path.write_text(raw_junit(pytest_case("test_m[x]", "tests.test_a.TestX", "309:C1")))
    assert rp.proof_figures(tmp_path, print, ("pytest",)) == {"proof:309:C1:pytest:tests.test_a.TestX.test_m[x]": 1}


@pytest.mark.proves("309:C1")
def test_an_async_test_is_declared_in_the_sources_too():
    text = 'import pytest\n\n@pytest.mark.proves("309:C1")\nasync def test_waits():\n    pass\n'
    assert rp.declarations(text, "pytest") == [("309", "1", "test_waits")]


@pytest.mark.proves("309:C1")
def test_a_declared_test_under_a_decorator_over_several_lines_is_declared_too():
    text = (
        'import pytest\n\n@pytest.mark.proves("309:C1")\n@pytest.mark.parametrize(\n    "x",\n    [1, (2, 3)],\n)\n'
        "@pytest.mark.slow\ndef test_waits(x):\n    pass\n"
    )
    assert rp.declarations(text, "pytest") == [("309", "1", "test_waits")]


@pytest.mark.parametrize(
    ("path", "zone", "is_test"),
    [
        ("core/domain/debussy/card/service.py", "domain", False),
        ("core/domain/tests/test_card.py", "domain", True),
        ("core/cli/debussy_cli/card.py", "edges", False),
        ("core/cli/tests/cli_harness.py", "edges", True),
        ("core/gateway/debussy_gateway/app.py", "edges", False),
        ("core/gateway/tests/test_gateway.py", "edges", True),
        ("core/console/src/App.tsx", "console", False),
        ("core/console/src/App.test.tsx", "console", True),
        ("core/console/src/__tests__/x.ts", "console", True),
        ("core/console/e2e/flow.ts", "console", True),
        ("core/conftest.py", "other", True),
        ("core/tools/report.py", "other", False),
        ("core/tools/tests/test_report.py", "other", True),
        ("core/domain/debussy/test_support/x.py", "domain", False),  # `test_support` is no `test_*.py` file nor a test folder
        ("core/pyproject.toml", "other", False),
    ],
)
def test_a_path_is_put_in_its_zone_and_said_test_or_production(path, zone, is_test):
    assert rp.zone_of(path) == (zone, is_test)


NUMSTAT = "\n".join(
    [
        "10\t0\tcore/domain/debussy/a.py",
        "5\t0\tcore/domain/tests/test_a.py",
        "7\t0\tcore/cli/debussy_cli/x.py",
        "5\t0\tcore/gateway/tests/test_g.py",
        "4\t0\tcore/console/src/App.tsx",
        "9\t0\tcore/console/src/gateway.gen.ts",
        "900\t0\tcore/uv.lock",
        "800\t0\tcore/console/pnpm-lock.yaml",
        "-\t-\tcore/console/public/logo.png",
        "6\t0\tcore/tools/report.py",
    ]
)


@pytest.mark.proves("437:C8")
def test_the_lines_by_zone_leave_out_lockfiles_generated_and_binary_files(tmp_path):
    runner = says({"hash-object": "EMPTY\n", "numstat": NUMSTAT})
    found = rp.loc_figures(runner, tmp_path)
    assert found == {
        "loc.domain.prod": 10,
        "loc.domain.tests": 5,
        "loc.edges.prod": 7,
        "loc.edges.tests": 5,
        "loc.console.prod": 4,
        "loc.console.tests": 0,
        "loc.other.prod": 6,
        "loc.other.tests": 0,
    }


def test_lines_that_cannot_be_counted_are_left_out_and_said(tmp_path, monkeypatch):
    monkeypatch.setattr(rp, "LISTS", {})
    monkeypatch.setattr(rp, "structure_figures", lambda runner, core, say: {})
    said: list[str] = []
    found = rp.report(says({"ruff": "[]", "ls-files": "", "hash-object": FileNotFoundError("git")}), tmp_path, said.append, fast=True)
    assert not any(k.startswith("loc.") for k in found)
    assert any("lines" in s for s in said)
    found = rp.report(says({"ruff": "[]", "ls-files": "", "hash-object": "E", "numstat": NUMSTAT}), tmp_path, said.append, fast=True)
    assert found["loc.edges.tests"] == 5  # both tracks carry the lines
