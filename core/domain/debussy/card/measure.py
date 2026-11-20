"""measure: what a card's tree measures, as the core computes it (ADR 0070): the kind of each file (source, test, or not measured), the
lines of each kind and what the card added and removed in each. Pure: it is handed the `Tree` the module Git read, and returns what the
journal's line `measured` keeps and says. The same tree always gives the same figures.

    measure(tree)   a `Measure`: the commit, whether the tree is dirty, its base, the files touched (`Touched`) and the lines by kind
    kind_of(path)   `source`, `test`, or empty (docs, lockfiles, configuration: not measured), by one rule for every language
    read_report(text)   the report of named numbers a repository's step wrote (`name -> number`), read without knowing any tool's format: what
                        is no finite number is ignored, and a text that is no flat JSON object is unreadable
    said(m)         the line's text, in French: « mesure 3f2a1c : source +120 -30, test +80 -0 (non commité), the minus being U+2212 »"""

from __future__ import annotations

import fnmatch
import json
import math
import posixpath
from dataclasses import dataclass, field
from typing import Literal, get_args

from debussy.git import Tree

KINDS = ("source", "test")
type Metric = Literal["lines", "concentration", "hotspots", "coverage", "tests", "complexity", "debts"]
METRICS: tuple[Metric, ...] = get_args(Metric.__value__)  # the seven, in the order a card shows them
CODE = frozenset(
    (".py .pyi .ts .tsx .js .jsx .mjs .cjs .vue .css .scss .go .rs .java .kt .rb .php .c .h .cc .cpp .hpp .cs .swift .sh .sql").split()  # noqa: SIM905
)  # a closed list: a file with another extension (a doc, a lockfile, a configuration) is not measured
TEST_FOLDERS = frozenset({"tests", "__tests__", "e2e"})
MINUS = "\N{MINUS SIGN}"
TEST_NAMES = ("test_*", "*_test.*", "*.test.*", "*.spec.*")
type Number = int | float
# The names of the report that a metric shows (the others are kept in the line and shown nowhere): what the card changed, then the
# repository's own reading. A name is `<metric>.<figure>`; the figure is what a person reads.
REPORTED: dict[Metric, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "coverage": (("patch_covered", "patch_total"), ("total", "lines", "branches")),
    "complexity": ((), ("python", "console")),
    "debts": ((), ("lists", "escapes")),
}


@dataclass(frozen=True)
class Touched:
    """A file the card changed: its kind, its lines in the tree measured, the lines added and removed."""

    path: str
    kind: str
    lines: int
    added: int
    removed: int


@dataclass(frozen=True)
class Measure:
    commit: str
    dirty: bool  # the tree holds more than its commit: what is not committed is measured too, a file not tracked is not
    base: str  # what the card is compared with (the merge-base with `origin/HEAD`); empty when there is none
    files: tuple[Touched, ...]  # the files of a measured kind that the card changed, by path
    lines: dict[str, int]  # the lines of the tree, by kind
    added: dict[str, int]
    removed: dict[str, int]
    report: dict[str, Number] = field(default_factory=dict)  # the named numbers of the repository's report, as it gave them
    unreadable: bool = False  # a report was given and could not be read: the metrics it feeds are absent


def kind_of(path: str) -> str:
    *folders, name = path.split("/")
    if posixpath.splitext(name)[1] not in CODE:
        return ""
    return "test" if TEST_FOLDERS & set(folders) or any(fnmatch.fnmatchcase(name, g) for g in TEST_NAMES) else "source"


def read_report(text: str) -> tuple[dict[str, Number], bool]:
    """The numbers of a report and whether it is unreadable. A report is a flat JSON object of `name: number`; a value that is no finite
    number (a string, a boolean, null, NaN, an infinity) is ignored, the report is not unreadable for it."""
    try:
        found = json.loads(text)
    except ValueError:
        return {}, True
    if not isinstance(found, dict):
        return {}, True
    return {n: v for n, v in found.items() if isinstance(v, int | float) and not isinstance(v, bool) and math.isfinite(v)}, False


def measure(tree: Tree, report: str | None = None) -> Measure:
    lines = dict.fromkeys(KINDS, 0)
    for path, n in tree.lines.items():
        if kind := kind_of(path):
            lines[kind] += n
    touched = sorted(
        (Touched(c.path, k, tree.lines.get(c.path, 0), c.added, c.removed) for c in tree.changes if (k := kind_of(c.path))),
        key=lambda t: t.path,
    )
    numbers, unreadable = read_report(report) if report is not None else ({}, False)
    return Measure(
        tree.commit,
        tree.dirty,
        tree.base,
        tuple(touched),
        lines,
        {k: sum(t.added for t in touched if t.kind == k) for k in KINDS},
        {k: sum(t.removed for t in touched if t.kind == k) for k in KINDS},
        numbers,
        unreadable,
    )


def said(m: Measure) -> str:
    by_kind = ", ".join(f"{k} +{m.added[k]} {MINUS}{m.removed[k]}" for k in KINDS)
    return f"mesure {m.commit} : {by_kind} ({'non commité' if m.dirty else 'commité'})" + (", rapport illisible" if m.unreadable else "")
