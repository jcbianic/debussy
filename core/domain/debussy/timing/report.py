"""report: the relevé's reading side. `top` reads the minute files of a window and answers the JSON document of schema 1; `render` draws it.

The document is the contract (`debussy timing top --json`): `schema`, `from`, `to`, `resolution`, `versions`, `mixed_versions`,
`truncated` (when a day reached its cap) and `rows`, a row per (kind, name) by `total_s`. Fields that a later ticket fills are `null` until then, so `schema`
stays 1 (`test_the_json_schema_is_frozen_until_schema_changes` freezes its fields). A percentile is the upper bound of its histogram case; `max_ms` is exact."""

from __future__ import annotations

import dataclasses
import datetime
import json
import math
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from debussy.timing import store
from debussy.timing.record import BOUNDS, where_of
from debussy.timing.store import EPOCH, day_of, file_of, history_of

KINDS = ("route", "step", "command", "timing")
SWEEP = "debussy/build.py::Debussy.sweep"  # the code of every step of the pass: one function runs them all
SHARED = ("route", "step", "timing")  # a command's ledger opens inside it: it has no shares


def stamp_of(epoch: float) -> str:
    return (EPOCH + datetime.timedelta(seconds=epoch)).isoformat(timespec="seconds").replace("+00:00", "Z")


def _percentile(b: list[int], share: float) -> float:
    total, seen = sum(b), 0
    for i, n in enumerate(b):
        seen += n
        if total and seen >= share * total:
            return round(BOUNDS[i], 3)
    return 0.0


@dataclasses.dataclass
class Window:
    """What a read of [lo, hi) found: the sums by (kind, name), the bounds used, their resolution, and when a day was cut."""

    sums: dict[tuple[str, str], Sum]
    lo: float
    hi: float
    resolution: str
    truncated: str | None

    @property
    def versions(self) -> list[str]:
        return sorted({v for s in self.sums.values() for v in s.versions})


def _days(lo: float, hi: float) -> list[datetime.date]:
    first, last = int(lo // 60), int(hi // 60)
    return sorted({day_of(m) for m in range(first, last + 1, 60 * 24)} | {day_of(last)})


def read_window(directory: Path, lo: float, hi: float, by: str | None = None) -> Window:
    """The lines of [lo, hi) added by (kind, name). A day still at the minute is read from its minute file, which wins when its history
    file exists too; a compacted day is read at the hour, and then the whole window is rounded out to hours and says so."""
    resolution = "minute"
    if any(not file_of(directory, d).exists() and history_of(directory, d).exists() for d in _days(lo, hi)):
        resolution, lo, hi = "hour", lo // 3600 * 3600, math.ceil(hi / 3600) * 3600
    sums: dict[tuple[str, str], Sum] = {}
    truncated: str | None = None
    for day in _days(lo, hi):
        minute_file = file_of(directory, day)
        if minute_file.exists():
            lines, span = store.read(minute_file), 1
            if truncated is None and (cut := store.cut(minute_file)) is not None:
                truncated = stamp_of(cut * 60 // 3600 * 3600)
        else:
            lines, span = store.read(history_of(directory, day)), 60
        for line in lines:
            try:
                minute, kind, name = int(line["t"]), str(line["k"]), str(line["x"])
                if (minute * 60 < hi and (minute + span) * 60 > lo) and not (by and kind != by):
                    sums.setdefault((kind, name), Sum()).add(line)
            except KeyError, TypeError, ValueError:
                continue  # a line of another shape is not this window's
    return Window(sums, lo, hi, resolution, truncated)


def _command_where(commands: Mapping[str, Callable[..., object]], name: str) -> str | None:
    """Where a command's code is, when the caller's table knows it; the table is asked by name, never listed."""
    fn = commands.get(name)
    return where_of(fn) if fn else None


def top(
    directory: Path,
    *,
    start: datetime.datetime,
    end: datetime.datetime,
    by: str | None = None,
    commands: Mapping[str, Callable[..., object]] = {},
) -> dict[str, Any]:
    """The names that took the most time between `start` and `end`, each with its figures. `by` keeps one kind."""
    found = read_window(directory, start.timestamp(), end.timestamp(), by)
    where: dict[str, dict[str, str]] = {}
    try:
        loaded = json.loads((directory / "where.json").read_text())
        where = loaded if isinstance(loaded, dict) else {}
    except OSError, ValueError:
        pass
    where["step"] = dict.fromkeys((n for k, n in found.sums if k == "step"), SWEEP)
    where["command"] = {n: w for k, n in found.sums if k == "command" if (w := _command_where(commands, n))}
    rows = [_row(kind, name, s, where.get(kind, {})) for (kind, name), s in found.sums.items()]
    rows.sort(key=lambda r: -float(r["total_s"]))
    return {
        "schema": 1,
        "from": stamp_of(found.lo),
        "to": stamp_of(found.hi),
        "resolution": found.resolution,
        "versions": found.versions,
        "mixed_versions": len(found.versions) > 1,
        "truncated": found.truncated,
        "rows": rows,
    }


RULE = "better if mean ratio <= 0.8, worse if >= 1.25, same otherwise; thin if n < 30 on either side"
THIN = 30


def _side(found: Window) -> dict[str, Any]:
    return {
        "from": stamp_of(found.lo),
        "to": stamp_of(found.hi),
        "resolution": found.resolution,
        "versions": found.versions,
        "mixed_versions": len(found.versions) > 1,
    }


def _per_call(s: Sum | None, kind: str) -> float | None:
    """SQL statements per call; none for a name that is absent from the window, or whose ledger opens inside it (a command)."""
    return round(s.statements / s.calls, 2) if s and s.calls and kind in SHARED else None


def _verdict(before: Sum | None, after: Sum | None) -> tuple[float | None, str]:
    """The ratio of the means and the verdict by the fixed rule; `thin` wins, and a name on one side only is thin."""
    if before is None or after is None or before.calls < THIN or after.calls < THIN or before.seconds <= 0:
        ratio = None
        if before and after and before.seconds > 0:
            ratio = round(after.seconds / after.calls / (before.seconds / before.calls), 4)
        return ratio, "thin"
    ratio = round(after.seconds / after.calls / (before.seconds / before.calls), 4)
    return ratio, "better" if ratio <= 0.8 else "worse" if ratio >= 1.25 else "same"


def compare(
    directory: Path,
    *,
    before: tuple[datetime.datetime, datetime.datetime],
    after: tuple[datetime.datetime, datetime.datetime],
    by: str | None = None,
) -> dict[str, Any]:
    """Two windows read alike and set side by side, a verdict per name by the rule in the document (schema 1). `by` keeps one kind."""
    first = read_window(directory, before[0].timestamp(), before[1].timestamp(), by)
    second = read_window(directory, after[0].timestamp(), after[1].timestamp(), by)
    rows: list[dict[str, Any]] = []
    for key in sorted(first.sums.keys() | second.sums.keys()):
        a, b = first.sums.get(key), second.sums.get(key)
        ratio, verdict = _verdict(a, b)
        rows.append(
            {
                "kind": key[0],
                "name": key[1],
                "n_before": a.calls if a else 0,
                "n_after": b.calls if b else 0,
                "mean_ratio": ratio,
                "p95_before_ms": _percentile(a.cases, 0.95) if a else None,
                "p95_after_ms": _percentile(b.cases, 0.95) if b else None,
                "statements_per_call_before": _per_call(a, key[0]),
                "statements_per_call_after": _per_call(b, key[0]),
                "verdict": verdict,
                "_total": (a.seconds if a else 0.0) + (b.seconds if b else 0.0),
            }
        )
    rows.sort(key=lambda r: -r["_total"])
    for r in rows:
        del r["_total"]
    return {"schema": 1, "rule": RULE, "before": _side(first), "after": _side(second), "rows": rows}


@dataclasses.dataclass
class Sum:
    """The lines of one (kind, name) in the window, added."""

    calls: int = 0
    seconds: float = 0.0
    waited: float = 0.0
    held: float = 0.0
    statements: int = 0
    errors: int = 0
    cases: list[int] = dataclasses.field(default_factory=lambda: [0] * len(BOUNDS))
    longest: float = 0.0
    slow: str | None = None
    versions: set[str] = dataclasses.field(default_factory=set)

    def add(self, line: dict[str, Any]) -> None:
        cases, version = [int(n) for n in line["b"]], str(line["v"])
        calls, seconds, waited, held, errors, longest = (float(line[k]) for k in ("c", "s", "w", "h", "e", "m"))
        self.statements += int(line.get("q", 0))
        self.calls, self.seconds, self.waited, self.held, self.errors = (
            self.calls + int(calls),
            self.seconds + seconds,
            self.waited + waited,
            self.held + held,
            self.errors + int(errors),
        )
        self.cases = [a + b for a, b in zip(self.cases, cases, strict=True)]
        self.versions.add(version)
        if longest >= self.longest:
            self.longest, self.slow = longest, (str(line["slow"]) if line.get("slow") else self.slow)


def _row(kind: str, name: str, s: Sum, where: dict[str, str]) -> dict[str, Any]:
    shares: dict[str, float | None] = {"wait_share": None, "held_share": None, "outside_share": None}
    if kind in SHARED and s.seconds > 0:
        whole = max(s.seconds, s.waited + s.held)
        wait, held = round(s.waited / whole, 4), round(s.held / whole, 4)
        shares = {"wait_share": wait, "held_share": held, "outside_share": round(1 - wait - held, 4)}
    return {
        "kind": kind,
        "name": name,
        "calls": s.calls,
        "total_s": round(s.seconds, 6),
        "mean_ms": round(s.seconds / s.calls * 1000, 3) if s.calls else 0.0,
        "p50_ms": _percentile(s.cases, 0.5),
        "p95_ms": _percentile(s.cases, 0.95),
        "max_ms": round(s.longest, 3),
        "errors": s.errors,
        **shares,
        "statements_per_call": round(s.statements / s.calls, 2) if kind in SHARED and s.calls else None,
        "where": where.get(name),
        "versions": sorted(s.versions),
        "slowest": {"path": s.slow, "ms": round(s.longest, 3)} if s.slow else None,
    }


def _cell(x: object, fmt: str = "{}") -> str:
    return "-" if x is None else fmt.format(x)


def _render_compare(report: dict[str, Any]) -> str:
    lines = [report["rule"]]
    for side in ("before", "after"):
        w = report[side]
        flag = "  MIXED VERSIONS" if w["mixed_versions"] else ""
        lines.append(f"{side:<7}{w['from']} .. {w['to']}  ({w['resolution']})  versions: {', '.join(w['versions']) or '-'}{flag}")
    lines.append(f"{'KIND':<8}{'NAME':<44}{'N_BEFORE':>9}{'N_AFTER':>8}{'RATIO':>8}{'P95_BEFORE':>11}{'P95_AFTER':>10}  VERDICT")
    for r in report["rows"]:
        lines.append(
            f"{r['kind']:<8}{r['name']:<44}{r['n_before']:>9}{r['n_after']:>8}{_cell(r['mean_ratio'], '{:.2f}'):>8}"
            f"{_cell(r['p95_before_ms'], '{:.0f}'):>11}{_cell(r['p95_after_ms'], '{:.0f}'):>10}  {r['verdict']}"
        )
    return "\n".join(lines)


def render(report: dict[str, Any]) -> str:
    """The report of `top` or of `compare` as a table, the figures of its JSON in columns; `-` is a `null`."""
    if "rule" in report:
        return _render_compare(report)
    cell = _cell

    head = f"{report['from']} .. {report['to']}  ({report['resolution']})  versions: {', '.join(report['versions']) or '-'}"
    if report["mixed_versions"]:
        head += "  MIXED VERSIONS"
    cols = f"{'KIND':<8}{'NAME':<44}{'CALLS':>7}{'TOTAL_S':>9}{'MEAN_MS':>9}{'P95_MS':>8}{'ERR':>5}{'WAIT':>6}{'HELD':>6}{'OUT':>6}  WHERE"
    lines = [head, cols]
    for r in report["rows"]:
        lines.append(
            f"{r['kind']:<8}{r['name']:<44}{r['calls']:>7}{r['total_s']:>9.2f}{r['mean_ms']:>9.1f}{r['p95_ms']:>8.0f}{r['errors']:>5}"
            f"{cell(r['wait_share'], '{:.2f}'):>6}{cell(r['held_share'], '{:.2f}'):>6}{cell(r['outside_share'], '{:.2f}'):>6}  {cell(r['where'])}"
        )
    return "\n".join(lines)
