"""git: what a card's branch changed, read from its board's clone: `git diff origin/HEAD...<branch>`, where the branch is named after
the card (`card-<n>` or `card-<n>-…`, the newest if several). What the card's sessions did through `Bash` leaves no `Edit` in their
stream, but it leaves commits. The text is read here and understood by `patch`.

    branch_diff(repo, card)   the card's branch and its diff, three lines of context; ("", "") if it has no branch
    head(repo, branch)        the short id of the branch's last commit; empty if git cannot say
    branch_head(repo, card)   the commit its branch is at, as (hash, date), none if it has no branch"""

from __future__ import annotations

import subprocess
from pathlib import Path

TIMEOUT = 30


def _git(repo: Path, *args: str) -> str:
    try:
        r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=TIMEOUT, check=False)
    except OSError, subprocess.TimeoutExpired:
        return ""
    return r.stdout if r.returncode == 0 else ""


def _branch(repo: Path, card: int) -> str:
    heads = _git(repo, "for-each-ref", "--sort=-committerdate", "--format=%(refname:short)", "refs/heads").split()
    return next((b for b in heads if b == f"card-{card}" or b.startswith(f"card-{card}-")), "")


def branch_head(repo: Path, card: int) -> tuple[str, str] | None:
    """The full hash and the date (ISO 8601) of the commit the newest branch of the card is at; None without a branch or a commit."""
    branch = _branch(repo, card)
    head = _git(repo, "log", "-1", "--format=%H %cI", branch).split() if branch else []
    return (head[0], head[1]) if len(head) == 2 else None


def branch_diff(repo: Path, card: int) -> tuple[str, str]:
    if not (branch := _branch(repo, card)):
        return "", ""
    return branch, _git(repo, "diff", "--no-color", "-U3", f"origin/HEAD...{branch}")


def head(repo: Path, branch: str) -> str:
    return _git(repo, "rev-parse", "--short", branch).strip()
