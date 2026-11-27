"""report: the named numbers Debussy's own repository gives its `debussy test` measure (ADR 0070), written as a flat JSON object
`name -> number` that the core keeps without reading any tool's format. It is Debussy's last default step (`checkout.default_steps`), run
in `core/` after the tests whose coverage it reads. It may run git and the linters: it is a step of the repository, not the core.
`--fast` is the fast track's report (ADR 0072, amended by card 198): it reads no coverage, calls no ESLint and reads no e2e JUnit, even
when a full suite left their files, and gives only `tests.pytest`, `.console`, `.slow`, `complexity.python` and the debts.

    coverage.total, .lines, .branches          what the tests execute, from `.venv/.coverage` (percent)
    coverage.patch_covered, .patch_total       the Python lines the branch adds that are statements, and those the tests executed
    tests.pytest, .console, .e2e             the tests each suite ran (a skipped one is no run), from the JUnit files the test steps write
    tests.slow                               those of any suite that took more than a second
    complexity.python, complexity.console      the functions above 10 (ruff C901, ESLint `complexity`)
    debts.lists, debts.escapes                 the entries of the lists that only shrink, and the escape hatches (noqa, type: ignore…)
    structure.interface.<module>, .deps, .edges   what the branch moved (HEAD minus the merge-base, zeros included) of a module's pinned
                                               `INTERFACE`, of the direct dependencies and of the import links between modules (grimp); in
                                               both tracks, left out and said when there is no merge-base or grimp

A number that cannot be computed is left out and said on stderr (a metric the report omits is shown absent, never 0); the script exits 0
whatever it could not compute. `python tools/report.py [--fast] [FILE]` writes FILE (default `.venv/debussy-report.json`)."""

from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

Runner = Callable[[Sequence[str], Path], str]  # a command and its folder to its output, whatever its exit code; OSError if it cannot start

MAX_COMPLEXITY = 10
DEFAULT_OUT = ".venv/debussy-report.json"
# The lists of the tests that only shrink (the architecture's and the console's gateway guard): a debt the repository named itself.
# One that is not found here fails `debts.lists` (a list renamed or removed is a line to change below), which the tests of this script hold.
LISTS = {
    "tests/test_architecture.py": (
        "FOR_TESTS",
        "VERBS_FOR_TESTS",
        "REACHED_BY_TESTS",
        "NAMED_ABOVE",
        "IN_RUN",
        "PERMISSIONS",
        "STILL_SAID",
    ),
    "tests/test_polled.py": ("TOUCHING",),
}
# What an escape hatch looks like. Built in pieces so that this file is no escape of its own.
ESCAPES = re.compile(
    "|".join(
        re.escape(x)
        for x in (
            "# no" + "qa",
            "type: " + "ignore",
            "pragma: no " + "cover",
            "eslint-" + "disable",
            "@ts-" + "ignore",
            "@ts-expect-" + "error",
        )
    )
)
SLOW_S = 1.0
# The JUnit files the test steps of `checkout.default_steps` write (pytest `--junitxml`, `node --test` with the junit reporter; both in folders
# git ignores), by the suite they name, from `core/`.
JUNIT = {
    "pytest": ".venv/junit-pytest.xml",
    "console": "console/node_modules/.junit-test.xml",
    "e2e": "console/node_modules/.junit-e2e.xml",
}
ESCAPED_FILES = (".py", ".ts", ".vue", ".mjs", ".js")


def run(argv: Sequence[str], cwd: Path) -> str:
    return subprocess.run(list(argv), cwd=cwd, capture_output=True, text=True, check=False).stdout


# ------------------------------------------------------------------------------------------------------------------------ coverage


def coverage_data(runner: Runner, core: Path) -> dict[str, object]:
    """The coverage the pytest step left, as `coverage json` says it."""
    return dict(json.loads(runner([sys.executable, "-m", "coverage", "json", "--data-file", ".venv/.coverage", "-o", "-"], core)))


def coverage_figures(data: dict[str, object]) -> dict[str, float]:
    t = data["totals"]
    assert isinstance(t, dict)
    lines, branches = t["covered_lines"] / t["num_statements"], t["covered_branches"] / t["num_branches"]
    return {
        "coverage.total": round(t["percent_covered"], 2),
        "coverage.lines": round(100 * lines, 2),
        "coverage.branches": round(100 * branches, 2),
    }


def added_lines(diff: str) -> dict[str, set[int]]:
    """The lines a zero-context diff adds to each file, by path."""
    found: dict[str, set[int]] = {}
    path = ""
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else ""
        elif path and (m := re.match(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@", line)):
            start, count = int(m[1]), int(m[2] or 1)
            found.setdefault(path, set()).update(range(start, start + count))
    return found


def patch_figures(runner: Runner, core: Path, data: dict[str, object]) -> dict[str, int]:
    """Of the Python lines the branch adds against its merge-base with `origin/HEAD`, those that are statements and those the tests ran."""
    base = runner(["git", "merge-base", "HEAD", "origin/HEAD"], core).strip()
    if not base:
        raise RuntimeError("no merge-base with origin/HEAD: no patch to measure")
    added = added_lines(runner(["git", "diff", "-U0", "--relative", "--no-color", "--no-ext-diff", base, "--", "*.py"], core))
    files = data["files"]
    assert isinstance(files, dict)
    covered = total = 0
    for name, f in files.items():
        mine = added.get(
            name[len(str(core)) + 1 :] if name.startswith(f"{core}/") else name, set()
        )  # a path of the data is absolute or not
        ran, missed = mine & set(f["executed_lines"]), mine & set(f["missing_lines"])
        covered, total = covered + len(ran), total + len(ran) + len(missed)
    return {"coverage.patch_covered": covered, "coverage.patch_total": total}


# ---------------------------------------------------------------------------------------------------------------------- complexity


def complexity_python(runner: Runner, core: Path) -> dict[str, int]:
    out = runner(
        [
            sys.executable,
            "-m",
            "ruff",
            "check",
            "--no-cache",
            "--select",
            "C901",
            "--config",
            f"lint.mccabe.max-complexity = {MAX_COMPLEXITY}",
            "--output-format",
            "json",
            ".",
        ],
        core,
    )
    return {"complexity.python": len(json.loads(out))}


def complexity_console(runner: Runner, console: Path) -> dict[str, int]:
    out = runner(["pnpm", "exec", "eslint", ".", "--format", "json", "--rule", f"complexity: [error, {MAX_COMPLEXITY}]"], console)
    return {"complexity.console": sum(1 for f in json.loads(out) for m in f["messages"] if m.get("ruleId") == "complexity")}


# ------------------------------------------------------------------------------------------------------------------------------ debts


def entries(node: ast.expr) -> int:
    """The entries of a literal list, set, tuple or dict (of such literals, the entries of its values); `set()` and the like hold none."""
    if isinstance(node, ast.Call):  # frozenset({...}), set()
        return sum(entries(a) for a in node.args)
    if isinstance(node, ast.Dict):
        if node.values and all(isinstance(v, ast.Dict | ast.Set | ast.List | ast.Tuple | ast.Call) for v in node.values):
            return sum(entries(v) for v in node.values)
        return len(node.keys)
    if isinstance(node, ast.Set | ast.List | ast.Tuple):
        return len(node.elts)
    return 0


def debts_lists(core: Path) -> dict[str, int]:
    """The entries of the lists that only shrink, named in `LISTS`, whatever way they grow (`NAME = {...}`, `NAME["x"] = {...}`)."""
    total = 0
    for file, names in LISTS.items():
        found: set[str] = set()
        for node in ast.parse((core / file).read_text()).body:
            if not isinstance(node, ast.Assign | ast.AnnAssign) or node.value is None:
                continue
            for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                base = target.value if isinstance(target, ast.Subscript) else target
                if isinstance(base, ast.Name) and base.id in names:
                    found.add(base.id)
                    total += entries(node.value)
        if missing := set(names) - found:
            raise LookupError(f"{file}: no list named {', '.join(sorted(missing))} (a list renamed or removed: change LISTS)")
    return {"debts.lists": total}


def debts_escapes(runner: Runner, core: Path) -> dict[str, int]:
    """The lines of the tracked sources and tests (below `core/`) that hold an escape hatch."""
    tracked = runner(["git", "ls-files", "-z"], core).split("\0")
    count = 0
    for name in tracked:
        if name.endswith(ESCAPED_FILES) and (path := core / name).is_file():
            count += sum(1 for line in path.read_text(errors="replace").splitlines() if ESCAPES.search(line))
    return {"debts.escapes": count}


# ------------------------------------------------------------------------------------------------------------------------------ tests


def junit_cases(text: str) -> list[float]:
    """The seconds of each test a JUnit file ran, a parametrized test being one each; a skipped test is no run."""
    return [float(c.get("time") or 0) for c in ET.fromstring(text).iter("testcase") if c.find("skipped") is None]


def junit_figures(core: Path, say: Callable[[str], None], suites: Sequence[str] | None = None) -> dict[str, int]:
    """The tests each of `suites` ran and those above a second, from the JUnit files there are; a file missing leaves its suite out, said."""
    found: dict[str, int] = {}
    slow, any_file = 0, False
    for suite in suites or tuple(JUNIT):
        name = JUNIT[suite]
        try:
            cases = junit_cases((core / name).read_text())
        except (OSError, ET.ParseError) as e:
            say(f"report: tests.{suite} left out: {e!r}")
            continue
        found[f"tests.{suite}"] = len(cases)
        slow, any_file = slow + sum(1 for t in cases if t > SLOW_S), True
    return {**found, **({"tests.slow": slow} if any_file else {})}


# -------------------------------------------------------------------------------------------------------------------------- structure

EDGES = """
import importlib.util, sys
import grimp
root = sys.argv[1]
dirs = {"debussy": f"{root}/core/domain", "debussy_cli": f"{root}/core/cli", "debussy_gateway": f"{root}/core/gateway"}
sys.path[:0] = dirs.values()
for pkg, d in dirs.items():
    spec = importlib.util.find_spec(pkg)
    if not spec or not spec.origin or not spec.origin.startswith(d):
        raise SystemExit(f"{pkg} is not the tree's: {spec and spec.origin}")
g = grimp.build_graph(*dirs, include_external_packages=False, cache_dir=None)
mods = [*sorted(g.find_children("debussy")), "debussy_cli", "debussy_gateway"]
print(sum(1 for a in mods for b in mods if a != b and g.direct_import_exists(importer=a, imported=b, as_packages=True)))
"""
WORKSPACE_FOLDERS = ("", "domain", "cli", "gateway")


def interface_sums(text: str) -> dict[str, int]:
    """The sum of each module's pinned `INTERFACE` pair, read from the architecture test's source."""
    for node in ast.parse(text).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "INTERFACE" for t in node.targets):
            pins = ast.literal_eval(node.value)
            return {name: sum(pair) for name, pair in pins.items()}
    raise LookupError("no INTERFACE in the architecture test")


def dependency_names(root: Path) -> set[str]:
    """The distinct direct dependencies of the manifests (PEP 503 names; the console's prefixed `npm:`), the workspace's own packages left out."""
    manifests = [root / "core" / f / "pyproject.toml" for f in WORKSPACE_FOLDERS] + sorted(root.glob("extensions/*/pyproject.toml"))
    own: set[str] = set()
    names: set[str] = set()

    def norm(name: str) -> str:
        return re.sub(r"[-_.]+", "-", name).lower()

    for path in manifests:
        data = tomllib.loads(path.read_text())
        own.add(norm(data["project"]["name"]))
        groups = [data["project"].get("dependencies", []), *data["project"].get("optional-dependencies", {}).values()]
        groups += list(data.get("dependency-groups", {}).values())
        names |= {norm(m[0]) for g in groups for r in g if isinstance(r, str) and (m := re.match(r"[A-Za-z0-9][A-Za-z0-9._-]*", r))}
    package = json.loads((root / "core/console/package.json").read_text())
    return (names - own) | {f"npm:{n}" for k in ("dependencies", "devDependencies") for n in package.get(k, {})}


def edge_count(runner: Runner, root: Path) -> int:
    """The ordered pairs of modules (the children of `debussy`, `debussy_cli`, `debussy_gateway`) where one imports the other, read by grimp
    in a process that puts the tree's own packages first and refuses to count another's."""
    return int(runner([sys.executable, "-I", "-c", EDGES, str(root)], root).strip())


def structure_move(runner: Runner, new: Path, old: Path, say: Callable[[str], None]) -> dict[str, int]:
    """What `new` moved of the structure against `old`, each family apart (one that cannot be read is left out and said)."""
    found: dict[str, int] = {}

    def interface() -> dict[str, int]:
        a, b = (interface_sums((r / "core/tests/test_architecture.py").read_text()) for r in (new, old))
        return {f"structure.interface.{m}": a.get(m, 0) - b.get(m, 0) for m in sorted(a | b)}

    for what, compute in (
        ("interface", interface),
        ("deps", lambda: {"structure.deps": len(dependency_names(new)) - len(dependency_names(old))}),
        ("edges", lambda: {"structure.edges": edge_count(runner, new) - edge_count(runner, old)}),
    ):
        try:
            found.update(compute())
        except Exception as e:
            say(f"report: structure {what} left out: {e!r}")
    return found


@contextmanager
def base_tree(runner: Runner, root: Path, base: str) -> Iterator[Path]:
    """The tracked files of commit `base`, exported in a temporary folder."""
    with tempfile.TemporaryDirectory() as tmp:
        tar = Path(tmp) / "base.tar"
        runner(["git", "archive", "--format=tar", "-o", str(tar), base], root)
        out = Path(tmp) / "tree"
        with tarfile.open(tar) as t:
            t.extractall(out, filter="data")
        yield out


def structure_figures(runner: Runner, core: Path, say: Callable[[str], None]) -> dict[str, int]:
    """The structure the branch moved against its merge-base with `origin/HEAD`; no merge-base, nothing."""
    base = runner(["git", "merge-base", "HEAD", "origin/HEAD"], core).strip()
    if not base:
        raise RuntimeError("no merge-base with origin/HEAD: no structure to compare")
    with base_tree(runner, core.parent, base) as old:
        return structure_move(runner, core.parent, old, say)


# ----------------------------------------------------------------------------------------------------------------------------- report


def report(
    runner: Runner, core: Path, say: Callable[[str], None] = lambda s: print(s, file=sys.stderr), fast: bool = False
) -> dict[str, float]:
    """Every number that can be computed; each metric apart, so that one that cannot leaves the others and is said. `fast`: the fast track's,
    with no coverage, no ESLint and no e2e, even when their files are there."""
    found: dict[str, float] = {}

    def take(what: str, compute: Callable[[], dict[str, int] | dict[str, float]]) -> None:
        try:
            found.update(compute())
        except Exception as e:  # a tool that is not there, an output that is not what it was: the number is left out
            say(f"report: {what} left out: {e!r}")

    holder: dict[str, dict[str, object]] = {}

    def coverage() -> dict[str, float]:
        holder["data"] = coverage_data(runner, core)
        return coverage_figures(holder["data"])

    if not fast:
        take("coverage", coverage)
        if "data" in holder:
            take("patch coverage", lambda: patch_figures(runner, core, holder["data"]))
    found.update(junit_figures(core, say, ("pytest", "console") if fast else None))  # one file missing leaves its own suite out
    take("python complexity", lambda: complexity_python(runner, core))
    if not fast:
        take("console complexity", lambda: complexity_console(runner, core / "console"))
    take("the lists", lambda: debts_lists(core))
    take("the escapes", lambda: debts_escapes(runner, core))
    take("structure", lambda: structure_figures(runner, core, say))
    return found


def main(argv: Sequence[str]) -> int:
    fast = bool(argv) and argv[0] == "--fast"
    rest = argv[1:] if fast else argv
    out = Path(rest[0] if rest else DEFAULT_OUT)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report(run, Path.cwd(), fast=fast), indent=1, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
