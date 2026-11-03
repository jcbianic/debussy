"""bin/pr-review: start one reviewer session on a builder's PR, in its worktree. The messages and the exit codes are the bash
script's (bin/pr-review.bash, kept for a way back); the work is `Chantiers.review` (service/_work.py).

  bin/pr-review <pr#> [spawn opts…]

The worktree first follows origin/<branch>, fast-forward only: diverged from it, or the fetch failed: refused (exit 5 or 2),
the worktree untouched. A stack floor (the base is the head of an open PR) is marked in runtime/review-floor/pr<N> for bin/sweep
and said in the prompt. The session id is the last line of stdout.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Mapping, Sequence, TextIO

from guildery.api.cli._chantiers import open_chantiers


def main(argv: Sequence[str], *, home: Path | str, environ: Mapping[str, str] | None = None, out: TextIO | None = None,
         err: TextIO | None = None, **kw) -> int:
    out, err = out or sys.stdout, err or sys.stderr
    if not argv or not argv[0]:
        err.write("pr-review: PR number required\n")
        return 1
    return open_chantiers(home, environ, out, err, **kw).review(argv[0], list(argv[1:]))
