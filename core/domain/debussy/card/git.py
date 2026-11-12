"""git: what a card's branch changed, read from its board's clone: the files of `git diff origin/HEAD...<branch>`, where the branch is
named after the card (`card-<n>` or `card-<n>-…`, the newest if several). What the card's sessions did through `Bash` leaves no
`Edit` in their stream, but it leaves commits.

    branch_changes(repo, card)   the files its branch changed, as (path, kind, added, removed, diff), none if it has no branch
    branch_head(repo, card)      the commit its branch is at, as (hash, date), none if it has no branch"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Literal

TIMEOUT = 30
CUT = 400  # lines of one file's diff kept, as a session's trace keeps them

Kind = Literal["edit", "write"]
Change = tuple[str, Kind, int, int, list[str]]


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


def branch_changes(repo: Path, card: int) -> list[Change]:
    if not (branch := _branch(repo, card)):
        return []
    return _parse(_git(repo, "diff", "--no-color", "-U1", f"origin/HEAD...{branch}"))


def _parse(text: str) -> list[Change]:
    files: list[Change] = []
    path, body = "", list[str]()
    kind: Kind = "edit"

    def close() -> None:
        if path:
            add, dele = sum(x.startswith("+") for x in body), sum(x.startswith("-") for x in body)
            files.append((path, kind, add, dele, body[:CUT]))

    for line in text.splitlines():
        if line.startswith("diff --git "):
            close()
            path, kind, body = line.rsplit(" b/", 1)[-1], "edit", []
        elif line.startswith("new file mode"):
            kind = "write"
        elif line.startswith("@@") or (body and not line.startswith(("index ", "--- ", "+++ ", "\\"))):
            body.append(line)
    close()
    return files
