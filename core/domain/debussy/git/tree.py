"""tree: what `debussy test` measures of a tree, read by Debussy itself, since a figure an agent deposited would only be its claim (ADR 0072):
the commit, whether the tree holds more than that commit, the base it is compared with, what it changed against that base (the working
tree included, renames followed) and the lines of every tracked file. Text is read here and counted; what a file is the work of
(source, test) and what the figures mean are its caller's.

    is_repository(root)  whether a folder holds a repository of its own
    position(folder)   where a folder stands against the branch it follows (`Position`): commit, branch, upstream, behind and ahead, the first
                 commits to pull, the tracked files modified, the last fetch and the command that pulls; one `status`, two with commits to pull
    unpushed(root)  whether the repository holds work no remote has: a local branch's commit, a stash, a linked worktree with work
    tree(root)   the tree whose root is `root`; None when git says nothing there (no repository, no commit, git that cannot run or
                 does not answer). Raises nothing.
    clone_tree(root, drawn, keep)   the shape of the clone at `root` (`Topology`): its trunk and its branches, the state of the root's worktree and
                 of the `drawn` branches' ones, the local branch each ref of `keep` found: 3 + D reads (D ≤ the drawn plus the root), no fetch and no lock; never None, git that
                 does not answer is `answered=False`.
    retire(root, folder, keep)   the one write of the module into a Product (ADR 0063 D3, amended by card 554): reads the worktree at `folder` now, asks
                 `keep(state)` why it must stay and, only when the answer is empty, `git worktree remove` it, never forced, branches and commits left
                 alone; returns `(why, said)`: `("", "")` removed, `(why, "")` kept for `why`, `("refused", words)` git said no or did not answer in time"""

from __future__ import annotations

import os
import shlex
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from debussy.git._process import DEFAULT_BRANCHES, Done, git
from debussy.git.branch import Ref, fetched, local
from debussy.git.repository import root as root_of
from debussy.git.topology import FORMAT, SEP, Topology, WorktreeState, read, status, worktrees
from debussy.git.topology import branch as heading
from debussy.kernel.clock import instant, stamp

RETIRE_TIMEOUT = 60.0  # one `worktree remove`: a hypothesis (card 554), ten times what a heavy worktree is expected to take; killed, it leaves a half-erased tree
CLONE_TIMEOUT = 5.0  # a read of a clone's refs that takes longer is not answering
BINARY_SNIFF = 8000  # a file with a NUL byte in its first bytes is binary, as git reads it


@dataclass(frozen=True)
class Change:
    """What a tracked file changed against the base: lines added and removed (its new path, when it was renamed)."""

    path: str
    added: int
    removed: int


@dataclass(frozen=True)
class Tree:
    commit: str  # the short id of HEAD
    dirty: bool  # the tree holds more than that commit: a change not committed, or a file not tracked (counted nowhere)
    base: str  # the short id of the merge-base with the remote's default branch (`DEFAULT_BRANCHES`); empty when git cannot say (nothing to compare with)
    changes: tuple[Change, ...]  # against the base, binary files left out; empty when there is no base
    lines: dict[str, int]  # the lines of each tracked file present in the tree, binary files left out


def tree(root: Path) -> Tree | None:
    status = git("status", "--porcelain", folder=root)
    tracked = git("ls-files", "-z", folder=root)
    found = ""
    for name in DEFAULT_BRANCHES:  # the remote's default branch, under the first name this clone has it
        merged = git("merge-base", "HEAD", f"origin/{name}", folder=root)
        if merged.ok and (found := merged.out.strip()):
            break
    # the short ids of the commit and of the base, in one read: in the order asked, the base said once when it is the commit
    ids = git("log", "--no-walk=unsorted", "--format=%h", "HEAD", *([found] if found else []), "--", folder=root)
    short = ids.out.split() if ids.ok else []
    if not short or not status.ok or not tracked.ok:
        return None
    lines = {p: n for p in sorted(tracked.out.split("\0")) if p and (n := _count(root / p)) is not None}
    base = short[-1] if found else ""
    diff = git("diff", "--numstat", "-z", "-M", found, folder=root) if base else None
    changes = _changes(diff.out) if diff is not None and diff.ok else ()
    return Tree(short[0], bool(status.out.strip()), base, changes, lines)


@dataclass(frozen=True)
class Drift:
    """How far a worktree is from the commit an agent deposited: `head`, the short id of its HEAD; `ahead`, the commits of
    `commit..HEAD`, None when `commit` is no ancestor of HEAD (a rebased branch, an unknown commit); `modified`, the lines of
    `status --porcelain`, the files not tracked included."""

    head: str
    ahead: int | None
    modified: int


def drift(root: Path, commit: str) -> Drift | None:
    """How far the worktree at `root` is from `commit`; None when git says nothing: `root` is no worktree's root (a folder inside
    another repository is not its own worktree), no commit, git that cannot run. Raises nothing."""
    prefix = git("rev-parse", "--show-prefix", folder=root)
    head = git("rev-parse", "--short", "HEAD", folder=root)
    status = git("status", "--porcelain", folder=root)
    if not (prefix.ok and head.ok and status.ok) or prefix.out.strip():
        return None
    ahead = None
    if git("merge-base", "--is-ancestor", commit, "HEAD", folder=root).ok:
        count = git("rev-list", "--count", f"{commit}..HEAD", folder=root)
        ahead = int(count.out.strip()) if count.ok and count.out.strip().isdigit() else None
    return Drift(head.out.strip(), ahead, len([x for x in status.out.splitlines() if x.strip()]))


def clone_tree(root: Path, drawn: Callable[[Topology], Collection[str]] = lambda _: (), keep: Sequence[Ref] = ()) -> Topology:
    """The shape of the clone whose root is `root`: one `for-each-ref` over its local branches and `refs/remotes/origin/HEAD` (each branch's
    ↑ and ↓ against the trunk counted by git), its last fetch and its worktrees. Without `origin/HEAD` the trunk is the branch checked out
    at the root, asked once more. `drawn` names, given the refs' shape, the branches whose worktree is read (one `status` each, and the root's): the
    cost is bounded by that choice, never by the clone's worktrees. `keep`: refs asked for, the local branch each finds is `kept` (what `drawn`
    sees too), by the rule a diff reads a head by. Nothing is fetched or locked and nothing raises: git that does not
    answer, or is older than 2.41, is `answered=False`; a worktree it does not answer in is `answered=False` too."""
    shape = _refs(root)
    if not shape.answered:
        return shape
    listed = git("--no-optional-locks", "worktree", "list", "--porcelain", folder=root, timeout=CLONE_TIMEOUT)
    detached, gone = worktrees(listed.out) if listed.ok else ((), frozenset[str]())
    names = [b.name for b in shape.branches]
    shape = replace(shape, kept=tuple(local(r, names) for r in keep))
    chosen = set(drawn(shape))
    branches = tuple(
        replace(b, state=_state(Path(b.worktree), str(Path(b.worktree)) in gone)) if b.name in chosen and b.worktree else b
        for b in shape.branches
    )
    return replace(shape, branches=branches, detached=detached, root=_state(root, False))


def retire(root: Path, folder: Path, keep: Callable[[WorktreeState], str]) -> tuple[str, str]:
    """The worktree at `folder` of the clone at `root`, read now, then removed when `keep` of that read says nothing: `git worktree remove`
    with no `--force`, so that git, which refuses a modified or untracked file, a lock, the main tree, has the last word. Raises nothing."""
    why = keep(_state(folder, False))
    if why:
        return why, ""
    done = git("worktree", "remove", str(folder), folder=root, timeout=RETIRE_TIMEOUT)
    reason = (done.err.strip().splitlines() or [done.said])[0].removeprefix("fatal: ")  # its first line is the reason, its last the advice to force
    return ("", "") if done.ok else ("refused", reason)


def _state(folder: Path, gone: bool) -> WorktreeState:
    """One worktree read: its `status` (never taking the index's lock), and the operation under way, read from its administrative folder."""
    if gone or not folder.is_dir():
        return WorktreeState(str(folder), missing=True)
    read_ = git("--no-optional-locks", "status", "--porcelain=v2", "--branch", folder=folder, timeout=CLONE_TIMEOUT)
    if not read_.ok:
        return WorktreeState(str(folder), answered=False)
    modified, conflict = status(read_.out)
    return WorktreeState(str(folder), modified=modified, conflict=conflict, operation=_operation(folder))


def _operation(folder: Path) -> str:
    """`rebase` or `merge` when one is under way in the worktree at `folder`: the marks git leaves in its administrative folder, which
    its `.git` file (a linked worktree) or folder names. Starts no process."""
    mark = folder / ".git"
    try:
        admin = mark.parent / mark.read_text().removeprefix("gitdir:").strip() if mark.is_file() else mark
    except OSError:
        return ""
    if (admin / "rebase-merge").exists() or (admin / "rebase-apply").exists():
        return "rebase"
    return "merge" if (admin / "MERGE_HEAD").exists() else ""


def _refs(root: Path) -> Topology:
    """The refs read: the branches and the trunk, with no worktree read yet."""

    def refs(base: str) -> Done:
        return git(
            "--no-optional-locks", "for-each-ref", "--sort=-committerdate", f"--format={FORMAT}{SEP}%(ahead-behind:{base})",
            "refs/heads", "refs/remotes/origin/HEAD", folder=root, timeout=CLONE_TIMEOUT,
        )  # fmt: skip

    default = refs("refs/remotes/origin/HEAD")
    if default.ok:
        return read(default.out, fetched(root))
    here = git("--no-optional-locks", "symbolic-ref", "--quiet", "--short", "HEAD", folder=root, timeout=CLONE_TIMEOUT)
    current = here.out.strip() if here.ok else ""
    own = refs(f"refs/heads/{current}") if current else None
    return read(own.out, fetched(root), trunk=current, trunk_from="head") if own is not None and own.ok else Topology()


def is_repository(root: Path) -> bool:
    """Whether `root` holds a repository of its own (its `.git`, a folder, or a file in a linked worktree): what a tree's root is."""
    return (root / ".git").exists()


def unpushed(root: Path) -> bool:
    """Whether the repository whose worktree is at `root` holds work that no remote has, beyond what `drift` says of its own HEAD: a commit
    of any local branch that is on no remote, a stash, a linked worktree (nested ones included) that is modified or whose HEAD is on no
    remote. True when git does not answer (git that cannot run, a command that fails): on a doubt the work is held. Raises nothing."""
    alone = git("rev-list", "--branches", "--not", "--remotes", "-n", "1", folder=root)
    stash = git("stash", "list", folder=root)
    listed = git("worktree", "list", "--porcelain", folder=root)
    if not (alone.ok and stash.ok and listed.ok) or alone.out.strip() or stash.out.strip():
        return True
    here = git("rev-parse", "--show-toplevel", folder=root).out.strip()
    for line in listed.out.splitlines():
        if not line.startswith("worktree "):
            continue
        linked = Path(line.removeprefix("worktree "))
        if str(linked) == here or not linked.is_dir():
            continue
        status = git("status", "--porcelain", folder=linked)
        head = git("rev-list", "HEAD", "--not", "--remotes", "-n", "1", folder=linked)
        if not (status.ok and head.ok) or status.out.strip() or head.out.strip():
            return True
    return False


def _count(path: Path) -> int | None:
    """The lines of a text file; None for what is not one: a binary file, a folder (a submodule), a file that is gone."""
    try:
        data = path.read_bytes() if path.is_file() else b"\0"
    except OSError:
        return None
    if b"\0" in data[:BINARY_SNIFF]:
        return None
    return data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)


def _changes(numstat: str) -> tuple[Change, ...]:
    """`git diff --numstat -z -M`: `added<TAB>removed<TAB>path<NUL>`, a rename `added<TAB>removed<TAB><NUL>old<NUL>new<NUL>`; `-` for a binary file."""
    parts, found, i = numstat.split("\0"), [], 0
    while i < len(parts):
        record, i = parts[i], i + 1
        if not record:
            continue
        added, removed, path = record.split("\t", 2)
        if not path:  # a rename: the old path, then the new one, which is the one that stays
            path, i = parts[i + 1], i + 2
        if added != "-":
            found.append(Change(path, int(added), int(removed)))
    return tuple(found)


@dataclass(frozen=True)
class Incoming:
    """A commit the upstream has and the folder has not."""

    commit: str  # short id
    subject: str
    when: str  # UTC stamp


@dataclass(frozen=True)
class Position:
    """Where a folder stands against the branch it follows, read locally: nothing fetched, nothing moved (card 343)."""

    answered: bool = False  # False: no repository there, or git did not answer
    commit: str = ""  # the short id of HEAD
    branch: str = ""  # empty when HEAD is detached
    upstream: str = ""  # `origin/main`; empty when none is followed
    gone: bool = False  # the followed branch is no longer on the remote
    behind: int = 0
    ahead: int = 0
    modified: int = 0  # tracked files modified (untracked ones are not counted)
    incoming: tuple[Incoming, ...] = ()  # the first commits to pull, newest first
    fetched: str = ""  # the stamp of the last fetch; empty when none
    pull: str = ""  # the command that pulls, empty when nothing is to pull


INCOMING = 5


def position(folder: Path) -> Position:
    """Where `folder`'s repository stands: one `status` (two when commits are to pull), no network, no lock (`--no-optional-locks`), no
    change of HEAD, branch or tree. Raises nothing; `answered=False` when there is no repository, with no process started."""
    at = root_of(folder)
    if at is None:
        return Position()
    r = git("--no-optional-locks", "status", "--porcelain=v2", "--branch", "--untracked-files=no", folder=folder, timeout=CLONE_TIMEOUT)
    if not r.ok:
        return Position()
    h = heading(r.out)
    modified, _ = status(r.out)
    incoming: tuple[Incoming, ...] = ()
    if h.behind:
        log = git(
            "--no-optional-locks",
            "log",
            f"-n{INCOMING}",
            f"--format=%h{SEP}%s{SEP}%cI",
            "HEAD..@{upstream}",
            folder=folder,
            timeout=CLONE_TIMEOUT,
        )
        if log.ok:
            incoming = tuple(
                Incoming(c, s, stamp(instant(w))) for line in log.out.splitlines() if len(f := line.split(SEP)) == 3 for c, s, w in [f]
            )
    pull = f"git -C {shlex.quote(str(folder))} pull {'--rebase' if h.ahead else '--ff-only'}" if h.behind else ""
    return Position(True, h.commit[:7], h.branch, h.upstream, h.gone, h.behind, h.ahead, modified, incoming, _fetched(at), pull)


def _fetched(at: Path) -> str:
    """The stamp of the last fetch: the mtime of `FETCH_HEAD`, looked at in a plain clone with no process; a linked worktree asks git."""
    if (at / ".git").is_dir():
        try:
            return stamp(os.stat(at / ".git" / "FETCH_HEAD").st_mtime)
        except OSError:
            return ""
    return fetched(at)
