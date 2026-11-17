"""repository: what is asked of a repository as git keeps it, for Debussy's own versions and for the steps `debussy test` runs: the
tags a remote repository publishes, a git command in a checkout, the command that brings a checkout up to date, and the root of the
tree a folder is in (a look at the folders, no process).

    tags(url)              the names of the tags `url` publishes (`git ls-remote --tags --refs`, nothing fetched); NOT_FOUND
                           (UPSTREAM) with why when it does not answer
    run(checkout, *args)   what `git -C checkout <args>` prints; NOT_FOUND (UPSTREAM) with why when it fails or cannot run
    PULL                   the command that brings a checkout up to date with the branch it follows, fast-forward only
    clone(url, folder)     a shallow copy of `url` in `folder`; NOT_FOUND (UPSTREAM) with why when it fails (a library of skills)
    update(folder)         that copy brought up to date with the branch it follows, fast-forward only
    root(folder)           the root of the tree `folder` is in, or None when it is in none"""

from __future__ import annotations

import subprocess
from pathlib import Path

from debussy.kernel.errors import not_found

TIMEOUT = 20.0
CLONE_TIMEOUT = 120.0
PULL = ("git", "pull", "--ff-only")


def tags(url: str) -> list[str]:
    try:
        r = subprocess.run(["git", "ls-remote", "--tags", "--refs", url], capture_output=True, text=True, timeout=TIMEOUT, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise not_found("UPSTREAM", f"{url}: {e}") from None
    if r.returncode != 0:
        raise not_found("UPSTREAM", f"{url}: {(r.stderr.strip().splitlines() or ['git ls-remote a échoué'])[-1]}")
    return [parts[1].removeprefix("refs/tags/") for line in r.stdout.splitlines() if len(parts := line.split()) == 2]


def run(checkout: Path, *args: str) -> str:
    try:
        r = subprocess.run(["git", "-C", str(checkout), *args], capture_output=True, text=True, timeout=TIMEOUT, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise not_found("UPSTREAM", f"{checkout}: {e}") from None
    if r.returncode != 0:
        raise not_found("UPSTREAM", f"{checkout}: {(r.stderr.strip().splitlines() or [f'git {args[0]} a échoué'])[-1]}")
    return r.stdout.strip()


def clone(url: str, folder: Path) -> None:
    folder.parent.mkdir(parents=True, exist_ok=True)
    try:
        r = subprocess.run(
            ["git", "clone", "--depth", "1", url, str(folder)], capture_output=True, text=True, timeout=CLONE_TIMEOUT, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        raise not_found("UPSTREAM", f"{url}: {e}") from None
    if r.returncode != 0:
        raise not_found("UPSTREAM", f"{url}: {(r.stderr.strip().splitlines() or ['git clone a échoué'])[-1]}")


def update(folder: Path) -> None:
    run(folder, *PULL[1:])


def root(folder: Path) -> Path | None:
    """The nearest folder, `folder` or above it, that holds a `.git` (a folder, or the file of a linked worktree)."""
    return next((p for p in (folder, *folder.parents) if (p / ".git").exists()), None)
