"""topology: the shape of a clone as `for-each-ref` says it, read as text and understood here (pure): the trunk, and each local branch with
its commits ahead of and behind the trunk, its upstream and its worktree. Which of them is drawn, and on which side, is its caller's.

    FIELDS, RECORD_SEPARATOR     the `--format` of the one `for-each-ref` that reads a clone, and what separates its fields
    Branched                     a local branch: its last commit, ↑ and ↓ against the trunk, its upstream, its worktree's path
    Topology                     what a clone's refs say: the trunk, its head, the branches newest first
    read(out, root, fetched_at)  `for-each-ref`'s output understood: the trunk is `refs/remotes/origin/HEAD`'s target, else `head`
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from debussy.kernel.clock import instant, stamp

SEP = "\x1f"
FIELDS = (
    "%(refname)",
    "%(objectname:short)",
    "%(subject)",
    "%(committerdate:iso-strict)",
    "%(upstream:short)",
    "%(upstream:track,nobracket)",
    "%(worktreepath)",
    "%(symref)",
    "%(HEAD)",
)
FORMAT = SEP.join(FIELDS)
_HEADS, _ORIGIN_HEAD = "refs/heads/", "refs/remotes/origin/HEAD"


@dataclass(frozen=True)
class Branched:
    """A local branch. `ahead` and `behind`: its commits the trunk does not have, and the trunk's it does not. `upstream`: the remote
    branch it follows, empty for none; `gone`: that branch was deleted; `unpushed`: its commits that upstream does not have."""

    name: str
    commit: str  # the short id of its last commit
    subject: str
    committed_at: str  # a stamp, UTC
    ahead: int
    behind: int
    upstream: str = ""
    gone: bool = False
    unpushed: int = 0
    worktree: str = ""  # where it is checked out, empty for nowhere


@dataclass(frozen=True)
class Topology:
    """What a clone's refs say, never fetched. `answered` False: git did not answer (no repository, a git too old to count). `trunk_from`:
    `origin` when the trunk is the remote's default branch, `head` when it is the branch of the clone's root (no `origin/HEAD`)."""

    answered: bool = False
    trunk: str = ""
    trunk_from: str = ""
    head: str = ""  # the short id of the trunk's last commit
    fetched_at: str = ""  # a stamp; empty when the clone was never fetched
    current: str = ""  # the branch checked out at the clone's root; empty for none (detached) or when unknown
    branches: tuple[Branched, ...] = ()  # the local branches but the trunk, newest first


def _track(track: str) -> tuple[bool, int]:
    """`upstream:track,nobracket` (`ahead 1, behind 2`, `gone`, empty): whether the upstream is gone, and the commits it lacks."""
    ahead = re.search(r"ahead (\d+)", track)
    return track.strip() == "gone", int(ahead.group(1)) if ahead else 0


def read(out: str, fetched_at: str, trunk: str = "", trunk_from: str = "origin") -> Topology:
    """The records of `for-each-ref --format=FORMAT` followed by each one's `ahead behind` figures, one per line. With `trunk` empty the
    trunk is what `refs/remotes/origin/HEAD` points at; without that ref nothing is understood (`answered=False`)."""
    records = [r for r in out.splitlines() if r]
    parsed = []
    for line in records:
        *fields, figures = line.split(SEP)
        if len(fields) != len(FIELDS):
            return Topology()
        parsed.append((fields, figures.split()))
    head = ""
    if not trunk:
        found = next((f for f, _ in parsed if f[0] == _ORIGIN_HEAD), None)
        if found is None or not found[7]:
            return Topology()
        trunk, head = found[7].removeprefix("refs/remotes/origin/"), found[1]
    branches, current = [], ""
    for f, counts in parsed:
        ref, commit, subject, date, upstream, track, worktree, _, here = f
        if not ref.startswith(_HEADS) or len(counts) != 2:
            continue
        name = ref.removeprefix(_HEADS)
        if here == "*":
            current = name
        if name == trunk and trunk_from == "head":
            head = commit
        if name == trunk:
            continue
        gone, unpushed = _track(track)
        branches.append(
            Branched(name, commit, subject, stamp(instant(date)), int(counts[0]), int(counts[1]), upstream, gone, unpushed, worktree)
        )
    return Topology(True, trunk, trunk_from, head, fetched_at, current, tuple(branches))
