"""bin/release-merge's entry point: the PR number and --check in, the decision printed, the exit code out.

Exit: 0 merged (--check: would merge) · 1 refused, the PR stays open · 2 error.
"""
from __future__ import annotations

import sys
from pathlib import Path

from guildery.service.pull_requests import PullRequests

USAGE = """  bin/release-merge <pr>           decide, then merge if every rule holds
  bin/release-merge <pr> --check   decide only (nothing merged, nothing written)"""


def main(argv: list[str], *, prs: PullRequests | None = None, home: Path | str | None = None) -> int:
    if not argv or not argv[0].isdigit() or argv[1:] not in ([], ["--check"]):
        print(USAGE, file=sys.stderr)
        return 2
    pr, check = int(argv[0]), argv[1:] == ["--check"]
    r = (prs or PullRequests.open(home)).merge(pr, into="release", check=check)
    if r.status == "error":
        if r.error:
            print(f"release-merge #{pr}: {r.error}", file=sys.stderr)
        return 2
    if r.status == "refused":
        print(f"refused #{pr} → {r.base}: " + "; ".join(r.reasons))
        return 1
    if r.status == "holds":
        print(f"#{pr} → {r.base}: every rule holds (--check, not merged)")
    else:
        print(f"merged #{pr} → {r.base} ({r.sha[:8]})")
    return 0
