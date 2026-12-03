"""align: what Debussy reads of the instance's root before it brings it up to its remote, and the one write it does there (ADR 0064 D5).
Debussy's own gesture, not an agent's (ADR 0063, D3): a fast-forward, never a merge, a rebase nor a commit.

    standing(root)   where the root is (`Standing`): its branch, the remote's default branch (`origin/HEAD`), the commits it has that the
                     remote lacks (`ahead`) and those it lacks (`behind`, as of the last fetch), the tracked files modified and the files
                     untracked; None-free: git that does not answer is a refusal (ALIGN_UNREAD)
    forward(root)    the root moved to `origin/<default>` by a fast-forward alone: its commit before and after and the paths that changed
                     (`Forwarded`); REFUSED (ALIGN_NOT_FORWARD) when the root is not behind in a straight line, and left as it was"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from debussy.git._process import Done, git
from debussy.kernel.errors import refused


@dataclass(frozen=True)
class Standing:
    branch: str  # the root's branch ("HEAD" when detached)
    default: str  # the remote's default branch, as `origin/HEAD` names it
    ahead: int  # commits the root has that `origin/<default>` has not
    behind: int  # commits `origin/<default>` has that the root has not (as of the last fetch)
    modified: tuple[str, ...] = ()  # tracked files that differ from HEAD, staged or not
    untracked: tuple[str, ...] = ()  # files git does not track and does not ignore


@dataclass(frozen=True)
class Forwarded:
    start: str  # the full id of the commit the root was on
    end: str  # and the one it is on now
    paths: tuple[str, ...] = ()  # what changed between them


def _ask(root: Path, *args: str) -> Done:
    r = git(*args, folder=root)
    if r.code == -1 or not r.ok:
        raise refused("ALIGN_UNREAD", f"git ne répond pas sur la racine de l'instance : {r.said or 'sans un mot'}")
    return r


def _lines(text: str) -> tuple[str, ...]:
    return tuple(line for line in text.splitlines() if line)


def standing(root: Path) -> Standing:
    branch = _ask(root, "rev-parse", "--abbrev-ref", "HEAD").out.strip()
    upstream = _ask(root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").out.strip()
    default = upstream.removeprefix("origin/")
    ahead, behind = (int(n) for n in _ask(root, "rev-list", "--left-right", "--count", f"HEAD...{upstream}").out.split())
    modified = _lines(_ask(root, "diff", "--name-only", "HEAD").out)
    untracked = _lines(_ask(root, "ls-files", "--others", "--exclude-standard").out)
    return Standing(branch, default, ahead, behind, modified, untracked)


def forward(root: Path) -> Forwarded:
    start = _ask(root, "rev-parse", "HEAD").out.strip()
    upstream = _ask(root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").out.strip()
    if not (r := git("merge", "--ff-only", "--quiet", upstream, folder=root)).ok:
        raise refused("ALIGN_NOT_FORWARD", f"la racine ne peut pas avancer en avance rapide : {r.said or 'sans un mot'}")
    end = _ask(root, "rev-parse", "HEAD").out.strip()
    return Forwarded(start, end, _lines(_ask(root, "diff", "--name-only", start, end).out))
