"""branch: what a branch changed, read from a clone: `git diff origin/HEAD...<branch>`, the branch found by its name (`<name>` or
`<name>-…`, the newest if several). The text is read here and understood by `patch`. What a branch is the work of is its caller's.

    branch_diff(repo, name)   the branch and its diff, three lines of context; ("", "") if there is none of that name
    head(repo, branch)        the short id of the branch's last commit; empty if git cannot say"""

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


def _branch(repo: Path, name: str) -> str:
    heads = _git(repo, "for-each-ref", "--sort=-committerdate", "--format=%(refname:short)", "refs/heads").split()
    return next((b for b in heads if b == name or b.startswith(f"{name}-")), "")


def branch_diff(repo: Path, name: str) -> tuple[str, str]:
    if not (branch := _branch(repo, name)):
        return "", ""
    return branch, _git(repo, "diff", "--no-color", "-U3", f"origin/HEAD...{branch}")


def head(repo: Path, branch: str) -> str:
    return _git(repo, "rev-parse", "--short", branch).strip()
