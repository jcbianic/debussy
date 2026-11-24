"""report: the relevé's reading side. `top` reads the minute files of a window and answers the JSON document of schema 1; `render` draws it.

The document is the contract (`debussy timing top --json`): `schema`, `from`, `to`, `resolution`, `versions`, `mixed_versions`,
`truncated` and `rows`, a row per (kind, name) by `total_s`. Fields that a later ticket fills are `null` until then, so `schema`
stays 1. A percentile is the upper bound of its histogram case; `max_ms` is exact."""

from __future__ import annotations

import dataclasses
import datetime
import json
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from debussy.timing.record import BOUNDS, EPOCH, day_of, file_of

KINDS = ("route", "step", "command", "timing")
SHARED = ("route", "step", "timing")  # a command's ledger opens inside it: it has no shares


def stamp_of(epoch: float) -> str:
    return (EPOCH + datetime.timedelta(seconds=epoch)).isoformat(timespec="seconds").replace("+00:00", "Z")


def _lines(path: Path) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    try:
        text = path.read_text()
    except OSError:
        return found
    for raw in text.splitlines():
        try:
            line = json.loads(raw)
        except ValueError:
            continue  # a torn line, the last of a crash
        if isinstance(line, dict):
            found.append(line)
    return found


def _percentile(b: list[int], share: float) -> float:
    total, seen = sum(b), 0
    for i, n in enumerate(b):
        seen += n
        if total and seen >= share * total:
            return round(BOUNDS[i], 3)
    return 0.0


def top(
    directory: Path,
    *,
    start: datetime.datetime,
    end: datetime.datetime,
    by: str | None = None,
    commands: Mapping[str, Callable[..., object]] = {},
) -> dict[str, Any]:
    """The names that took the most time between `start` and `end`, each with its figures. `by` keeps one kind."""
    lo, hi = start.timestamp(), end.timestamp()
    first, last = int(lo // 60), int(hi // 60)  # a minute is in when it overlaps the window
    days = {day_of(m) for m in (first, last)} | {day_of(m) for m in range(first, last + 1, 60 * 24)}
    where: dict[str, dict[str, str]] = {}
    try:
        loaded = json.loads((directory / "where.json").read_text())
        where = loaded if isinstance(loaded, dict) else {}
    except OSError, ValueError:
        pass
    sums: dict[tuple[str, str], Sum] = {}
    for day in sorted(days):
        for line in _lines(file_of(directory, day)):
            try:
                minute, kind, name = int(line["t"]), str(line["k"]), str(line["x"])
                if (minute * 60 < hi and (minute + 1) * 60 > lo) and not (by and kind != by):
                    sums.setdefault((kind, name), Sum()).add(line)
            except KeyError, TypeError, ValueError:
                continue  # a line of another shape is not this window's
    rows = [_row(kind, name, s, where.get(kind, {})) for (kind, name), s in sums.items()]
    rows.sort(key=lambda r: -float(r["total_s"]))
    versions = sorted({v for s in sums.values() for v in s.versions})
    return {
        "schema": 1,
        "from": stamp_of(lo),
        "to": stamp_of(hi),
        "resolution": "minute",
        "versions": versions,
        "mixed_versions": len(versions) > 1,
        "truncated": None,
        "rows": rows,
    }


@dataclasses.dataclass
class Sum:
    """The lines of one (kind, name) in the window, added."""

    calls: int = 0
    seconds: float = 0.0
    waited: float = 0.0
    held: float = 0.0
    errors: int = 0
    cases: list[int] = dataclasses.field(default_factory=lambda: [0] * len(BOUNDS))
    longest: float = 0.0
    slow: str | None = None
    versions: set[str] = dataclasses.field(default_factory=set)

    def add(self, line: dict[str, Any]) -> None:
        cases, version = [int(n) for n in line["b"]], str(line["v"])
        calls, seconds, waited, held, errors, longest = (float(line[k]) for k in ("c", "s", "w", "h", "e", "m"))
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
        "statements_per_call": None,
        "where": where.get(name),
        "versions": sorted(s.versions),
        "slowest": {"path": s.slow, "ms": round(s.longest, 3)} if s.slow else None,
    }


def render(report: dict[str, Any]) -> str:
    """The report as a table, the figures of `top --json` in columns; `-` is a `null`."""

    def cell(x: object, fmt: str = "{}") -> str:
        return "-" if x is None else fmt.format(x)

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
