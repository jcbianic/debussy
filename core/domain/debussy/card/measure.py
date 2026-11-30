"""measure: what a card's tree measures, as the core computes it (ADR 0070): the kind of each file (source, test, or not measured), the
lines of each kind and what the card added and removed in each. Pure: it is handed the `Tree` the module Git read, and returns what the
journal's line `measured` keeps and says. The same tree always gives the same figures.

    measure(tree)   a `Measure`: the commit, whether the tree is dirty, its base, the files touched (`Touched`) and the lines by kind
    kind_of(path)   `source`, `test`, or empty (docs, lockfiles, configuration: not measured), by one rule for every language
    nature_of(path) `source`, `test`, `config`, `docs` or `generated`, by the path alone (the diff's grouping; a test is `kind_of`'s)
    grown(m)        the files above the p95 of their kind that the card makes grow (the card's reading of the concentration)
    read_report(text)   the report of named numbers a repository's step wrote (`name -> number`), read without knowing any tool's format: what
                        is no finite number is ignored, and a text that is no flat JSON object is unreadable
    compare / hot   what the history gives a measure, frozen in its line: the delta of each named number against the reference (the last measure
                    of the last card of the board that ended in success), and the five files most touched by the last `WINDOW` such cards
    said(m)         the line's text, in French: « mesure 3f2a1c : source +120 -30, test +80 -0 (non commité), the minus being U+2212 »"""

from __future__ import annotations

import fnmatch
import json
import math
import posixpath
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal, get_args

from debussy.git import Tree

KINDS = ("source", "test")
type Metric = Literal["lines", "concentration", "hotspots", "coverage", "tests", "complexity", "debts", "structure"]
METRICS: tuple[Metric, ...] = get_args(Metric.__value__)  # the eight, in the order a card shows them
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
    "complexity": ((), ("total", "python", "console")),  # `total`: a repository that counts it once; the others are Debussy's own
    "debts": ((), ("lists", "escapes")),
    "tests": ((), ("total", "pytest", "console", "e2e", "slow")),  # the counts (all, or by suite), and the tests above a second
}
WINDOW = 50  # the cards that ended in success whose files the hot spots weigh
STRUCTURE = (
    "structure."  # the prefix of what the branch moved of the structure (HEAD minus the merge-base): `deps`, `edges`, `interface.<module>`
)
TIME = "time."  # the prefix of a duration the CLI took (seconds): `time.<step>` and `time.total`, the one figure that is not deterministic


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
    p95: dict[str, int] = field(default_factory=dict)  # the nearest-rank 95 % file size, by kind (none: no file)
    top5: dict[str, float] = field(default_factory=dict)  # the lines share of the largest 5 % of files (rounded up), by kind
    report: dict[str, Number] = field(default_factory=dict)  # the named numbers of the repository's report, as it gave them
    unreadable: bool = False  # a report was given and could not be read: the metrics it feeds are absent
    deltas: dict[str, Number] = field(
        default_factory=dict
    )  # each named number against the reference's, those both have (none: no reference)
    hot: tuple[
        tuple[str, int, int], ...
    ] = ()  # the five files of the window weighing most: (path, cards that touched it, lines in this tree)
    hot_share: float = 0.0  # their share of the weight of every file the window touched


def _is_test(path: str) -> bool:
    *folders, name = path.split("/")
    return bool(TEST_FOLDERS & set(folders)) or any(fnmatch.fnmatchcase(name, g) for g in TEST_NAMES)


def kind_of(path: str) -> str:
    if posixpath.splitext(path)[1] not in CODE:
        return ""
    return "test" if _is_test(path) else "source"


type Nature = Literal["source", "test", "config", "docs", "generated"]
GENERATED = ("*.lock", "*-lock.yaml", "*-lock.json", "*.min.*", "*.gen.*")
GENERATED_FOLDERS = frozenset({"dist", ".nuxt"})
CONFIG = ("*.json", "*.yaml", "*.yml", "*.toml", "*.ini", "*.cfg")


def nature_of(path: str) -> Nature:
    """What a changed file is for the reader of a diff: generated, test (the rule `kind_of` applies), docs, configuration, else source.
    The first that matches wins, by the path alone."""
    *folders, name = path.split("/")
    if GENERATED_FOLDERS & set(folders) or any(fnmatch.fnmatchcase(name, g) for g in GENERATED):
        return "generated"
    if _is_test(path) and (posixpath.splitext(name)[1] in CODE or not any(fnmatch.fnmatchcase(name, g) for g in CONFIG)):
        return "test"
    if name.endswith(".md") or "docs" in folders:
        return "docs"
    if any(fnmatch.fnmatchcase(name, g) for g in CONFIG) or name.startswith("."):
        return "config"
    return "source"


def _concentration(sizes: list[int]) -> tuple[int, float]:
    """The p95 at the nearest rank and the share of the lines the largest 5 % of files (rounded up) hold, of a kind's file sizes."""
    ordered = sorted(sizes)
    n = len(ordered)
    top = ordered[n - -(-n * 5 // 100) :]
    total = sum(ordered)
    return ordered[-(-n * 95 // 100) - 1], round(sum(top) / total, 2) if total else 0.0


def grown(m: Measure) -> tuple[str, ...]:
    """The files of the card above the p95 of their kind (in the tree measured) whose net growth is positive."""
    return tuple(t.path for t in m.files if t.kind in m.p95 and t.lines > m.p95[t.kind] and t.added > t.removed)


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


def compare(numbers: Mapping[str, Number], reference: Measure | None) -> dict[str, Number]:
    """The delta of each named number the reference has too (rounded: no float noise); none without a reference."""
    return {n: round(v - reference.report[n], 2) for n, v in numbers.items() if reference and n in reference.report}


def hot(lines: Mapping[str, int], window: Sequence[Measure]) -> tuple[tuple[tuple[str, int, int], ...], float]:
    """The five files of the tree weighing most, and their share of the whole weight: a file weighs the cards of the window that touched
    it times its lines in the tree measured (a file that is no longer there weighs nothing)."""
    touched = Counter(t.path for m in window for t in m.files)
    weights = sorted(((n * lines[p], p, n) for p, n in touched.items() if lines.get(p)), key=lambda w: (-w[0], w[1]))
    total = sum(w for w, _, _ in weights)
    return tuple((p, n, lines[p]) for _, p, n in weights[:5]), round(sum(w for w, _, _ in weights[:5]) / total, 2) if total else 0.0


def measure(
    tree: Tree,
    report: str | None = None,
    timings: Mapping[str, float] | None = None,
    window: Sequence[Measure] = (),
) -> Measure:
    """`window`: the final measures of the cards of the board that ended in success, the last one first (the reference is the first)."""
    sizes: dict[str, list[int]] = {k: [] for k in KINDS}
    for path, n in tree.lines.items():
        if kind := kind_of(path):
            sizes[kind].append(n)
    lines = {k: sum(v) for k, v in sizes.items()}
    spread = {k: _concentration(v) for k, v in sizes.items() if v}
    touched = sorted(
        (Touched(c.path, k, tree.lines.get(c.path, 0), c.added, c.removed) for c in tree.changes if (k := kind_of(c.path))),
        key=lambda t: t.path,
    )
    numbers, unreadable = read_report(report) if report is not None else ({}, False)
    numbers |= {f"{TIME}{n}": round(v, 1) for n, v in (timings or {}).items() if math.isfinite(v) and v >= 0}  # kept whatever the report
    spots, share = hot(tree.lines, window[:WINDOW])
    return Measure(
        tree.commit,
        tree.dirty,
        tree.base,
        tuple(touched),
        lines,
        {k: sum(t.added for t in touched if t.kind == k) for k in KINDS},
        {k: sum(t.removed for t in touched if t.kind == k) for k in KINDS},
        {k: p for k, (p, _) in spread.items()},
        {k: share for k, (_, share) in spread.items()},
        numbers,
        unreadable,
        compare(numbers, window[0] if window else None),
        spots,
        share,
    )


def said(m: Measure) -> str:
    by_kind = ", ".join(f"{k} +{m.added[k]} {MINUS}{m.removed[k]}" for k in KINDS)
    big = grown(m)
    return (
        f"mesure {m.commit} : {by_kind} ({'non commité' if m.dirty else 'commité'})"
        + (f" ; au-dessus du p95 et en croissance : {', '.join(big)}" if big else "")
        + (", rapport illisible" if m.unreadable else "")
    )
