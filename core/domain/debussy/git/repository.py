"""repository: what is asked of a repository as git keeps it, for Debussy's own versions and for the steps `debussy test` runs: the
tags a remote repository publishes, a git command in a checkout, the command that brings a checkout up to date, and the root of the
tree a folder is in (a look at the folders, no process).

    tags(url)              the names of the tags `url` publishes (`git ls-remote --tags --refs`, nothing fetched); NOT_FOUND
                           (UPSTREAM) with why when it does not answer
    head(repo, ref)        the short id of the commit `ref` (HEAD) is at; None when git cannot say, never raises
    run(checkout, *args)   what `git -C checkout <args>` prints; NOT_FOUND (UPSTREAM) with why when it fails or cannot run: a debt
                           of the dev mode (ADR 0064 D2), see its docstring
    PULL                   the command that brings a checkout up to date with the branch it follows, fast-forward only
    clone(url, folder)     a shallow copy of `url` in `folder`; NOT_FOUND (UPSTREAM) with why when it fails (a library of skills)
    update(folder)         that copy brought up to date with the branch it follows, fast-forward only
    root(folder)           the root of the tree `folder` is in, or None when it is in none"""

from __future__ import annotations

from pathlib import Path

from debussy.git._process import git
from debussy.kernel.errors import not_found

CLONE_TIMEOUT = 120.0  # a whole copy of a repository, not a question: longer than the launcher's default
PULL = ("git", "pull", "--ff-only")


def tags(url: str) -> list[str]:
    r = git("ls-remote", "--tags", "--refs", url)
    if not r.ok:
        raise not_found("UPSTREAM", f"{url}: {r.said or 'git ls-remote a échoué'}")
    return [parts[1].removeprefix("refs/tags/") for line in r.out.splitlines() if len(parts := line.split()) == 2]


def head(repo: Path, ref: str = "HEAD") -> str | None:
    """The short id of the commit `ref` is at in `repo`; None when git cannot say (no repository, no such ref). Raises nothing."""
    r = git("rev-parse", "--short", ref, folder=repo)
    return (r.out.strip() or None) if r.ok else None


def run(checkout: Path, *args: str) -> str:
    """DEBT, dated: the one caller left is `runtime.update.commits`, a dev instance's check, which composes git arguments of its own.
    It goes with the dev mode (ADR 0064 D2), and `run` with it; no new caller."""
    r = git(*args, folder=checkout)
    if not r.ok:
        raise not_found("UPSTREAM", f"{checkout}: {r.said or f'git {args[0]} a échoué'}")
    return r.out.strip()


def clone(url: str, folder: Path) -> None:
    folder.parent.mkdir(parents=True, exist_ok=True)
    r = git("clone", "--depth", "1", url, str(folder), timeout=CLONE_TIMEOUT)
    if not r.ok:
        raise not_found("UPSTREAM", f"{url}: {r.said or 'git clone a échoué'}")


def update(folder: Path) -> None:
    r = git(*PULL[1:], folder=folder)
    if not r.ok:
        raise not_found("UPSTREAM", f"{folder}: {r.said or 'git pull a échoué'}")


def root(folder: Path) -> Path | None:
    """The nearest folder, `folder` or above it, that holds a `.git` (a folder, or the file of a linked worktree)."""
    return next((p for p in (folder, *folder.parents) if (p / ".git").exists()), None)
