"""workspace: where a session works, read from its folder with `git`: the repository, the branch, whether the folder is a linked
worktree. Nothing is claimed: a folder that is not a repository (or has no `git` to ask) says nothing, and the fields stay empty."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from debussy.session.views import WorkspaceView


def _git(cwd: str, *args: str) -> str:
    try:
        out = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, timeout=3, check=False)
    except OSError, subprocess.SubprocessError:
        return ""
    return out.stdout.strip() if out.returncode == 0 else ""


def repo_name(url: str) -> str:
    """`https://github.com/o/n.git` and `git@github.com:o/n.git` are both `o/n`."""
    m = re.search(r"[:/]([^/:]+/[^/:]+?)(?:\.git)?/?$", url)
    return m.group(1) if m else url


def facts(cwd: str) -> WorkspaceView:
    if not cwd or not Path(cwd).is_dir():
        return WorkspaceView(cwd=cwd)
    git_dir, common = ([*_git(cwd, "rev-parse", "--path-format=absolute", "--git-dir", "--git-common-dir").split("\n"), "", ""])[:2]
    return WorkspaceView(
        repo=repo_name(_git(cwd, "config", "--get", "remote.origin.url")) if git_dir else "",
        branch=_git(cwd, "symbolic-ref", "--short", "-q", "HEAD") or _git(cwd, "rev-parse", "--short", "HEAD"),  # a branch, else the commit
        cwd=cwd,
        linked=bool(git_dir) and git_dir != common,
    )
