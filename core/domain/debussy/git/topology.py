"""topology: the shape of a clone as `for-each-ref` says it, read as text and understood here (pure): the trunk, and each local branch with
its commits ahead of and behind the trunk, its upstream and its worktree. Which of them is drawn, and on which side, is its caller's.

    FIELDS, RECORD_SEPARATOR     the `--format` of the one `for-each-ref` that reads a clone, and what separates its fields
    Branched                     a local branch: its last commit, ↑ and ↓ against the trunk, its upstream, its worktree's path
    Topology                     what a clone's refs say: the trunk, its head, the branches newest first, the worktrees' states, the
                                 local branch each ref asked for found
    WorktreeState                what `status` says of one worktree: gone, modified files, a conflict, a rebase or a merge under way
    Detached                     a worktree whose HEAD is no branch: its path and its commit (listed, never drawn)
    read(out, root, fetched_at)  `for-each-ref`'s output understood: the trunk is `refs/remotes/origin/HEAD`'s target, else `head`
    worktrees(out)               `worktree list --porcelain` understood: the detached HEADs and the paths whose folder is gone
    status(out)                  `status --porcelain=v2` understood: the files modified and whether one is in conflict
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
class WorktreeState:
    """What git says of one worktree. `answered` False: git did not answer in time (nothing else is known); `missing`: its folder is gone;
    `modified`: the files changed, untracked ones included; `conflict`: a file is in conflict; `operation`: `rebase`, `merge` or empty."""

    path: str
    answered: bool = True
    missing: bool = False
    modified: int = 0
    conflict: bool = False
    operation: str = ""


@dataclass(frozen=True)
class Detached:
    """A worktree whose HEAD is on no branch: where it is and its commit (short id)."""

    path: str
    commit: str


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
    state: WorktreeState | None = None  # what is read of that worktree; None when the branch is not drawn or has none
    own: bool = False  # its upstream is the branch of its own name on origin: `unpushed` is then read against its pull request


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
    root: WorktreeState | None = None  # the clone's root, read; None when nothing was read
    detached: tuple[Detached, ...] = ()  # the worktrees on no branch
    kept: tuple[str, ...] = ()  # for each ref asked to be kept (`clone_tree`'s `keep`), the local branch it found; empty for none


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
            Branched(
                name,
                commit,
                subject,
                stamp(instant(date)),
                int(counts[0]),
                int(counts[1]),
                upstream,
                gone,
                unpushed,
                worktree,
                own=upstream == f"origin/{name}",
            )
        )
    return Topology(True, trunk, trunk_from, head, fetched_at, current, tuple(branches))


SHORT = 7


def worktrees(out: str) -> tuple[tuple[Detached, ...], frozenset[str]]:
    """`worktree list --porcelain`: blocks of `worktree <path>`, `HEAD <sha>`, then `branch <ref>` or `detached`, and `prunable <why>` when
    the folder is gone. The detached ones, and the paths whose folder is gone (`prunable`)."""
    detached, gone = [], set()
    for block in out.split("\n\n"):
        fields = {k: v for k, _, v in (line.partition(" ") for line in block.splitlines())}
        path = fields.get("worktree", "")
        if not path:
            continue
        if "prunable" in fields:
            gone.add(path)
        if "detached" in fields:
            detached.append(Detached(path, fields.get("HEAD", "")[:SHORT]))
    return tuple(detached), frozenset(gone)


def status(out: str) -> tuple[int, bool]:
    """`status --porcelain=v2 --branch`: lines `1` and `2` (changed, renamed), `?` (untracked) count as files modified, `u` is a conflict."""
    kinds = [line[:1] for line in out.splitlines() if line[:2] in ("1 ", "2 ", "u ", "? ")]
    return sum(k != "u" for k in kinds), "u" in kinds


@dataclass(frozen=True)
class Heading:
    """What the `# branch.*` headers of `status --porcelain=v2 --branch` say."""

    commit: str = ""  # the full id of HEAD; empty before the first commit
    branch: str = ""  # empty when HEAD is detached
    upstream: str = ""  # the branch followed, `origin/main`; empty when it follows none
    ahead: int = 0
    behind: int = 0
    gone: bool = False  # it follows a branch the remote no longer has: headers say the upstream but no `branch.ab`


def branch(out: str) -> Heading:
    """The headers `# branch.oid`, `branch.head`, `branch.upstream` and `branch.ab` understood."""
    h = {
        k: v for line in out.splitlines() if line.startswith("# branch.") and len(parts := line[2:].split(" ", 1)) == 2 for k, v in [parts]
    }
    ab = h.get("branch.ab", "").split()
    upstream = h.get("branch.upstream", "")
    name = h.get("branch.head", "")
    oid = h.get("branch.oid", "")
    return Heading(
        "" if oid == "(initial)" else oid,
        "" if name in ("", "(detached)") else name,
        upstream,
        int(ab[0].lstrip("+")) if len(ab) == 2 else 0,
        int(ab[1].lstrip("-")) if len(ab) == 2 else 0,
        bool(upstream) and not ab,
    )
