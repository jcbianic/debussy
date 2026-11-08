"""bin/pr-size's entry point: the arguments, the box printed, the exit code."""
from __future__ import annotations

import sys
from pathlib import Path

from guildery.service.pull_requests import PullRequests

HELP = """pr-size — how much product code a PR really adds, as a box for its body.

  bin/pr-size <pr>             print the box for product PR <pr>
  bin/pr-size <pr> --update    and upsert it into the PR body (bin/sweep runs this)
  bin/pr-size --local [base]   the current worktree's HEAD vs origin/<base>
                               (default: RELEASE_BRANCH): builders check before pushing

"App code" = added lines in product code that are neither tests, docs,
tooling, lockfiles, comments nor blank. Categories and comment detection are
the product's own (scripts/loc-history: the loc-history report and `make
pr-metrics`), so the numbers match what the product repo reports. Caps come
from guildery.conf (PR_MAX_*), the same ones norms/L5-quality.md states.
"""


def main(argv: list[str], *, prs: PullRequests | None = None, home: Path | str | None = None) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(HELP)
        return 0
    prs = prs or PullRequests.open(home)
    try:
        if argv[0] == "--local":
            print(prs.size(None, base=argv[1] if len(argv) > 1 else None).box)
        else:
            print(prs.size(argv[0], update="--update" in argv[1:]).box)
    except RuntimeError as e:   # GitError, GithubError
        print(f"pr-size: {e}", file=sys.stderr)
        return 1
    return 0
