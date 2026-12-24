"""The run summary of a lane of the `full` job (card 396): per suite the tests passed, failed and skipped and the time, then the failing tests
with the first line of their message, then the figures of `debussy-report.json` when the lane wrote it, less its `proof:*`: a line per criterion,
at 0 for the suites the other lanes run.
`python tools/ci_summary.py [--report FILE] NAME=JUNIT...` prints Markdown, for `$GITHUB_STEP_SUMMARY`; a file missing is said, not an error."""

from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

CUT = 160


def first_line(text: str) -> str:
    line = (text.strip().splitlines() or [""])[0]
    return line if len(line) <= CUT else line[:CUT] + "…"


def read(path: Path) -> tuple[list[int | float], list[str]]:
    """[passed, failed, skipped, seconds] of a JUnit file, and its failing tests."""
    passed = failed = skipped = 0
    seconds = 0.0
    failures: list[str] = []
    for case in ET.fromstring(path.read_text()).iter("testcase"):
        seconds += float(case.get("time") or 0)
        bad = case.find("failure") if case.find("failure") is not None else case.find("error")
        if bad is not None:
            failed += 1
            name = ".".join(p for p in (case.get("classname"), case.get("name")) if p)
            failures.append(f"`{name}`: {first_line(bad.get('message') or bad.text or '')}")
        elif case.find("skipped") is not None:
            skipped += 1
        else:
            passed += 1
    return [passed, failed, skipped, seconds], failures


def summary(suites: dict[str, Path], report: Path | None) -> str:
    rows = ["## Suites", "", "| suite | passed | failed | skipped | time |", "| --- | --- | --- | --- | --- |"]
    failing: list[str] = []
    for name, path in suites.items():
        if not path.is_file():
            rows.append(f"| {name} | no report |  |  |  |")
            continue
        try:
            (p, f, s, t), fails = read(path)
        except ET.ParseError:
            rows.append(f"| {name} | JUnit illisible |  |  |  |")
            continue
        rows.append(f"| {name} | {p} | {f} | {s} | {t:.1f} s |")
        failing += [f"- {name} {line}" for line in fails]
    out = rows + (["", "## Failing tests", "", *failing] if failing else [])
    if report and report.is_file():
        figures = {k: v for k, v in json.loads(report.read_text()).items() if isinstance(v, int | float) and not k.startswith("proof:")}
        out += ["", "## Measures", "", *(f"- `{k}`: {v}" for k, v in sorted(figures.items()))]
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> None:
    report = None
    if argv[:1] == ["--report"]:
        report, argv = Path(argv[1]), argv[2:]
    print(summary({a.partition("=")[0]: Path(a.partition("=")[2]) for a in argv}, report), end="")


if __name__ == "__main__":
    main(sys.argv[1:])
