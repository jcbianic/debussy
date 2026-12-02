"""measure: what a card's tree measures, as the core computes it (ADR 0072): the kind of each file (source, test, or not measured), the
lines of each kind and what the card added and removed in each. Pure: it is handed the `Tree` the module Git read, and returns what the
journal's line `measured` keeps and says. The same tree always gives the same figures.

    measure(tree)   a `Measure`: the commit, whether the tree is dirty, its base, the files touched (`Touched`) and the lines by kind
    kind_of(path)   `source`, `test`, or empty (docs, lockfiles, configuration: not measured), by one rule for every language
    nature_of(path) `source`, `test`, `config`, `docs` or `generated`, by the path alone (the diff's grouping; a test is `kind_of`'s)
    grown(m)        the files above the p95 of their kind that the card makes grow (the card's reading of the concentration)
    read_report(text)   the report of named numbers a repository's step wrote (`name -> number`), read without knowing any tool's format: what
                        is no finite number is ignored, and a text that is no flat JSON object is unreadable; its one closed key,
                        `structure` (ADR 0072, card 310), is kept whole as a `Structure` or dropped whole, never half
    Structure       the edges, interface names and files by brick the branch moved, as the report gave them; `structure_data` and
                    `read_structure` are the two places that know its JSON form (the journal's line and the report)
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
from debussy.kernel.usual import UsualRange

KINDS = ("source", "test")
type Suite = Literal["fast", "full"]  # the suite a measure was taken by: the fast track of `debussy test --fast`, or the rest
type Metric = Literal["lines", "concentration", "hotspots", "coverage", "tests", "complexity", "debts", "structure"]
METRICS: tuple[Metric, ...] = get_args(Metric.__value__)  # the eight, in the order a card shows them
type Tracked = Literal["cost", "lead", "stay"] | Metric
TRACKABLE: tuple[Tracked, ...] = ("cost", "lead", "stay", *METRICS)
"""The closed vocabulary of the figures a board may track (ADR 0078, amendment of card 260), in the order a card shows them. Each name
is one figure, in one unit, which a target set by hand is written in:

- `cost`: the card's cost in dollars, its sub-cards included (ADR 0078, D4);
- `lead`: the delivery time, from the card's birth to its success (D3);
- `stay`: the net stay in a state (D2), read state by state;
- `lines`: net lines, those the card added less those it removed (lines);
- `concentration`: the large files that grow (a count);
- `hotspots`: the hot spots the card touches (a count);
- `coverage`: the coverage of the card's patch, in percent from 0 to 100: 80 is written 80, not 0.8;
- `tests`: the tests the card adds (a count);
- `complexity`: the complex functions (a count);
- `debts`: the declared debts (a count);
- `structure`: the moves of structure (a count).

The lead figure of each metric is what the card changes, never the repository's total. A name the repository's report does not give
yet is accepted all the same: it is listed, with no value invented (ADR 0072, D4)."""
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


type Pair = tuple[str, str]  # an edge (a, b): a imports b; or an interface name (brick, Name)
type Unmeasured = Literal["console", "tool"]
FAMILIES = ("bricks", "edges", "names")


@dataclass(frozen=True)
class Moved:
    added: tuple[Pair, ...] = ()
    removed: tuple[Pair, ...] = ()


@dataclass(frozen=True)
class Structure:
    """What the branch moved of the structure, by brick (ADR 0072 D4, amended by card 310). The core keeps it without knowing what a brick
    of the repository is. A family is given, or `None` and said `tool` in `unmeasured`; an empty list never means « not measured »."""

    unmeasured: Mapping[str, Unmeasured]  # what is not measured, and why
    bricks: Mapping[str, tuple[str, ...]] | None = None  # the files touched, by brick
    edges: Moved | None = None
    names: Moved | None = None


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
    suite: Suite | Literal[""] = ""  # the suite it was taken by (card 259); "": a line written before it was kept, not recorded
    reference: int | None = None  # the card it was compared with (the first of the window); None: none, or not recorded
    usual: Mapping[str, UsualRange] = field(
        default_factory=dict
    )  # the usual range of each tracked figure when it was taken (card 261); none: no range
    structure: Structure | None = None  # the branch's structure by brick (card 310); None: the report gave none, or a line written before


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


PROOF = "proof:"  # a test that declares a criterion: `proof:<card>:Cn:<suite>:<test>`, 1 when the suite ran it, 0 when it did not


def _strings(x: object) -> tuple[str, ...] | None:
    return tuple(sorted(x)) if isinstance(x, list) and all(isinstance(i, str) for i in x) else None


def _pairs(x: object) -> tuple[Pair, ...] | None:
    if not isinstance(x, list) or not all(isinstance(p, list) and len(p) == 2 and all(isinstance(i, str) for i in p) for p in x):
        return None
    return tuple(sorted((a, b) for a, b in x))


def _moved(x: object) -> Moved | None:
    if not isinstance(x, dict) or set(x) != {"added", "removed"}:
        return None
    added, removed = _pairs(x["added"]), _pairs(x["removed"])
    return Moved(added, removed) if added is not None and removed is not None else None


def read_structure(x: object) -> Structure | None:
    """The `Structure` a report's `structure` key holds, or None when it is not of the closed form: the keys are those of the family
    and `unmeasured`, which is there and says `console` or `tool`; each family is given or said `tool`, never both nor neither."""
    if not isinstance(x, dict) or set(x) - {*FAMILIES, "unmeasured"}:
        return None
    why = x.get("unmeasured")
    if not isinstance(why, dict) or not all(isinstance(k, str) and v in get_args(Unmeasured.__value__) for k, v in why.items()):
        return None
    if any((f in x) == (why.get(f) == "tool") for f in FAMILIES):
        return None
    bricks = None
    if "bricks" in x:
        raw = x["bricks"]
        found = {b: _strings(files) for b, files in raw.items()} if isinstance(raw, dict) else None
        if found is None or any(v is None for v in found.values()):
            return None
        bricks = {b: v for b, v in found.items() if v is not None}
    edges, names = (_moved(x[f]) if f in x else None for f in ("edges", "names"))
    if ("edges" in x and edges is None) or ("names" in x and names is None):
        return None
    return Structure(dict(why), bricks, edges, names)


def structure_data(s: Structure) -> dict[str, object]:
    """The JSON form of a `Structure`, the one `read_structure` reads back."""
    data: dict[str, object] = {"unmeasured": dict(s.unmeasured)}
    if s.bricks is not None:
        data["bricks"] = {b: list(files) for b, files in s.bricks.items()}
    for family in ("edges", "names"):
        if (moved := getattr(s, family)) is not None:
            data[family] = {"added": [list(p) for p in moved.added], "removed": [list(p) for p in moved.removed]}
    return data


def read_report(text: str) -> tuple[dict[str, Number], bool, Structure | None]:
    """The numbers of a report, whether it is unreadable, and its `structure` when well formed. A report is a flat JSON object of
    `name: number`; a value that is no finite number (a string, a boolean, null, NaN, an infinity) is ignored, the report is not
    unreadable for it. The key `structure` is no number: it is read by `read_structure`, and dropped whole when malformed."""
    try:
        found = json.loads(text)
    except ValueError:
        return {}, True, None
    if not isinstance(found, dict):
        return {}, True, None
    numbers = {
        n: v for n, v in found.items() if n != "structure" and isinstance(v, int | float) and not isinstance(v, bool) and math.isfinite(v)
    }
    return numbers, False, read_structure(found["structure"]) if "structure" in found else None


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
    *,
    suite: Suite = "full",
    reference: int | None = None,
    usual: Mapping[str, UsualRange] | None = None,
    card: int | None = None,
) -> Measure:
    """`window`: the final measures of the cards of the board that ended in success, the last one first (the reference is the first,
    `reference` the number of its card). `suite` is the one the measure is taken by. `card`: the card measured; of the proofs the report
    names (`proof:<card>:Cn:…`, ADR 0072 amended by card 309) only its own are kept, those of past cards staying in the code."""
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
    numbers, unreadable, structure = read_report(report) if report is not None else ({}, False, None)
    numbers = {n: v for n, v in numbers.items() if not n.startswith(PROOF) or n.startswith(f"{PROOF}{card}:")}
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
        suite,
        reference,
        dict(usual or {}),
        structure,
    )


type Reads = Literal["value", "zero", "unchanged", "absent"]
type Why = Literal["", "fast", "unreadable", "baseless", "no_patch"]


@dataclass(frozen=True)
class Head:
    """The headline figure of a metric: what the card changed. `reads` tells the four readings apart: a `value`; `zero`, a counted or read
    zero; `unchanged`, a gap that is nil; `absent`, the measure gives nothing (`value` None, never 0), and `why` when it knows."""

    value: Number | None
    reads: Reads
    why: Why = ""


def _absent(why: Why = "") -> Head:
    return Head(None, "absent", why)


def _head(value: Number, nil: Reads) -> Head:
    return Head(value, nil if value == 0 else "value")


def _gap(m: Measure, metric: str, names: tuple[str, ...]) -> Head:
    """The sum of the gaps against the reference of the figures a metric names; absent when none was compared (unreadable report, then no
    reference recorded, else unknown)."""
    found = [m.deltas[n] for f in names if (n := f"{metric}.{f}") in m.deltas]
    if found:
        return _head(round(sum(found), 2), "unchanged")
    return _absent("unreadable" if m.unreadable else "baseless" if m.suite and m.reference is None else "")


def heads(m: Measure) -> dict[Metric, Head]:
    """The headline figure of each of the eight metrics, in their order: the rule the card and the range share (ADR 0072, card 259). Pure."""
    big = set(grown(m))
    hit = {t.path for t in m.files}
    covered, total = m.report.get("coverage.patch_covered"), m.report.get("coverage.patch_total")
    if covered is None or total is None:
        coverage = _absent("unreadable" if m.unreadable else "fast" if m.suite == "fast" else "")
    elif total == 0:
        coverage = _absent("no_patch")
    else:
        coverage = _head(round(100 * covered / total, 1), "zero")
    moved = [v for n, v in m.report.items() if n.startswith(STRUCTURE)]
    return {
        "lines": _head(sum(m.added.values()) - sum(m.removed.values()), "unchanged"),
        "concentration": _head(len(big), "zero") if m.p95 else _absent(),
        "hotspots": _head(sum(1 for p, _, _ in m.hot if p in hit), "zero")
        if m.hot
        else _absent("baseless" if m.suite and m.reference is None else ""),
        "coverage": coverage,
        "tests": _gap(m, "tests", ("pytest", "console", "e2e")),
        "complexity": _gap(m, "complexity", ("python", "console")),
        "debts": _gap(m, "debts", ("lists", "escapes")),
        "structure": _head(sum(1 for v in moved if v), "unchanged") if moved else _absent("unreadable" if m.unreadable else ""),
    }


def figures(m: Measure) -> dict[str, float]:
    """The figure of each metric a measure gives, by name: its headline, and none for a metric it does not give. The one definition of a
    card's figure, at the writing of a range and at its reading (ADR 0072, card 261)."""
    return {k: h.value for k, h in heads(m).items() if h.value is not None}


def said(m: Measure) -> str:
    by_kind = ", ".join(f"{k} +{m.added[k]} {MINUS}{m.removed[k]}" for k in KINDS)
    big = grown(m)
    return (
        f"mesure {m.commit} : {by_kind} ({'non commité' if m.dirty else 'commité'})"
        + (f" ; au-dessus du p95 et en croissance : {', '.join(big)}" if big else "")
        + (", rapport illisible" if m.unreadable else "")
    )
