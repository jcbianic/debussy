"""bin/testrun's entry point: `testrun -- <command>` runs the command and exits with its code (128+N if a signal N
killed it), recording the run for the Labo; recording never changes the exit code."""
from __future__ import annotations

import sys
from pathlib import Path

from guildery.service.pull_requests import PullRequests

USAGE = """  testrun -- <command> [args…]"""


def say(tag: str, text: str) -> None:
    print(f"{tag}: {text}", file=sys.stderr, flush=True)


def main(argv: list[str], *, prs: PullRequests | None = None, home: Path | str | None = None) -> int:
    if argv[:1] == ["--"]:
        argv = argv[1:]
    if not argv:
        print(USAGE, file=sys.stderr)
        return 2
    return (prs or PullRequests.open(home, say=say, lenient=True)).run_tests(argv)
