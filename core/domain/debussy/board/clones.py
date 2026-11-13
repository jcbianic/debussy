"""clones: a board's clone on this machine, a git clone of its repository, where its cards' work lands. Debussy makes it in the
instance's runtime (`<runtime>/clones/<board>`) unless a path is designated for it.

    present(path)            whether a git clone is there
    origin(path)             the repository, owner/name, a clone's `origin` names on GitHub ("" when it names none, or cannot be read)
    make(url, path)          `git clone url path`, or its failure refused (CLONE)
    github(repo)             the URL of a repository, owner/name, on GitHub"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from debussy.kernel.errors import refused

GITHUB = re.compile(
    r"(?:https?://(?:[^@/]+@)?|ssh://git@|git@)github\.com[/:]([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?", re.IGNORECASE
)
TIMEOUT = 600  # a clone may be big; it runs with the brick's lock released


def github(repo: str) -> str:
    return f"https://github.com/{repo}.git"


def present(path: Path) -> bool:
    return (path / ".git").exists()


def origin(path: Path) -> str:
    """The repository a clone's `origin` names, owner/name, when it is a GitHub address (https or ssh, `.git` or not)."""
    try:
        r = subprocess.run(
            ["git", "-C", str(path), "config", "--get", "remote.origin.url"], capture_output=True, text=True, timeout=30, check=False
        )
    except OSError, subprocess.TimeoutExpired:
        return ""
    m = GITHUB.fullmatch(r.stdout.strip()) if r.returncode == 0 else None
    return m.group(1) if m else ""


def make(url: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        r = subprocess.run(["git", "clone", "-q", url, str(path)], capture_output=True, text=True, timeout=TIMEOUT, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise refused("CLONE", f"git clone {url} a échoué : {e}") from None
    if r.returncode != 0:
        raise refused("CLONE", f"git clone {url} a échoué : {r.stderr.strip() or r.returncode}")
