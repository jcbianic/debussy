"""branch: what a branch changed, read from a clone: `git diff origin/HEAD...<branch>`, the branch found by its name (`<name>` or
`<name>-…`, the newest if several). The text is read here and understood by `patch`. What a branch is the work of is its caller's.

    branch_changes(repo, name)   the branch found, its files as numbered rows and its last commit; None if there is no branch of that
                                 name or git does not answer there. Raises nothing."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from debussy.git._process import git
from debussy.git.patch import FilePatch, parse
from debussy.git.repository import head


@dataclass(frozen=True)
class BranchChanges:
    branch: str  # the branch found: `name`, or `name-…`, the most recent
    files: tuple[FilePatch, ...]  # what it changed against `origin/HEAD`, three lines of context
    commit: str  # its last commit, the short id; empty if git cannot say


def branch_changes(repo: Path, name: str) -> BranchChanges | None:
    listed = git("for-each-ref", "--sort=-committerdate", "--format=%(refname:short)", "refs/heads", folder=repo)
    found = next((b for b in listed.out.split() if listed.ok and (b == name or b.startswith(f"{name}-"))), "")
    if not found:
        return None
    diff = git("diff", "--no-color", "-U3", f"origin/HEAD...{found}", folder=repo)
    return BranchChanges(found, tuple(parse(diff.out)) if diff.ok else (), head(repo, found) or "")
