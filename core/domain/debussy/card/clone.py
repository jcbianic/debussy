"""clone: the tree of a board's clone as the Director reads it, pure (card 254): which side a branch is on, which are drawn, in which order.
A branch is *at work* when it has a worktree and *at rest* when it has none; at most `LIMIT` are drawn, the clone's root first, then the
branches with a worktree, then the rest, each group newest first; the others are counted, not drawn.

    LIMIT                                 how many branches are drawn
    side(branch)                          `work` or `rest`
    drawn(topology)                       the names of the branches drawn, whose worktree is read: the choice, made before the read
    unread(board, state, …)               the view of a clone that was not read: `absent`, `missing` or `mute`
    read(board, topology, …)              the view of a clone that was read: its drawn branches, the others, what is at work and at rest
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from debussy.card.views import CloneBranch, CloneDetached, CloneTree, CloneWorktree
from debussy.git import Branched, Topology, WorktreeState

LIMIT = 15


def side(b: Branched) -> Literal["work", "rest"]:
    return "work" if b.worktree else "rest"


def _worktree(s: WorktreeState | None) -> CloneWorktree | None:
    return None if s is None else CloneWorktree(**vars(s))


def _seen(b: Branched, current: str) -> CloneBranch:
    return CloneBranch(side=side(b), current=b.name == current, **{**vars(b), "state": _worktree(b.state)})


def _ranked(seen: Sequence[CloneBranch]) -> list[CloneBranch]:
    """The drawing's order: `seen` is newest first, and a sort that is stable keeps it inside each group."""
    return sorted(seen, key=lambda b: (not b.current, b.side != "work"))


def drawn(t: Topology) -> list[str]:
    """The names of the branches that are drawn: the choice `read` makes, said before git reads their worktrees (which is what costs)."""
    return [b.name for b in _ranked([_seen(b, t.current) for b in t.branches])[:LIMIT]]


def unread(
    board: str,
    board_name: str,
    state: Literal["absent", "missing", "mute"],
    repository: str,
    repositories: Sequence[str],
    path: str,
    at: str,
) -> CloneTree:
    return CloneTree(
        board=board, board_name=board_name, repository=repository, repositories=list(repositories), path=path, state=state, read_at=at
    )


def read(board: str, board_name: str, repository: str, repositories: Sequence[str], path: str, t: Topology, at: str) -> CloneTree:
    """The clone's branches in the order of the drawing, the root's worktree and the detached HEADs beside them."""
    seen = [_seen(b, t.current) for b in t.branches]
    ranked = _ranked(seen)
    return CloneTree(
        board=board,
        board_name=board_name,
        repository=repository,
        repositories=list(repositories),
        path=path,
        state="read",
        trunk=t.trunk,
        trunk_from=t.trunk_from,
        head=t.head,
        fetched_at=t.fetched_at,
        read_at=at,
        branches=ranked[:LIMIT],
        others=ranked[LIMIT:],
        at_work=sum(b.side == "work" for b in seen),
        at_rest=sum(b.side == "rest" for b in seen),
        root=_worktree(t.root),
        detached=[CloneDetached(path=d.path, commit=d.commit) for d in t.detached],
    )
