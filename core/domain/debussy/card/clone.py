"""clone: the tree of a board's clone as the Director reads it, pure (card 254): which side a branch is on, which are drawn, in which order.
A branch is *at work* when it has a worktree, an open card or a live session, and *at rest* when it has none; at most `LIMIT` are drawn,
the clone's root first, then the branches of an open card, those with a live session, those with a worktree, then the rest, each group
newest first; the branch of a finished card is never drawn, whatever it has; the others are counted, not drawn.

    LIMIT                                 how many branches are drawn
    Tied                                  a card tied to a branch: its number, title, whether it is open, its live sessions, its pull request
    tie(topology, cards)                  the card each branch is tied to: one of those whose ref found it, an open one before a finished one
    drawn(topology, cards)                the names of the branches drawn, whose worktree is read: the choice, made before the read
    unread(board, state, …)               the view of a clone that was not read: `absent`, `missing` or `mute`
    read(board, topology, cards, …)       the view of a clone that was read: its drawn branches, the others, what is at work and at rest
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from debussy.card.views import CloneBranch, CloneDetached, CloneTree, CloneWorktree
from debussy.git import Branched, Topology, WorktreeState
from debussy.session import SessionView

LIMIT = 15
ALIVE = ("held", "starting", "running")  # the statuses of a session that is alive: the ones `model._working` counts


@dataclass(frozen=True)
class Tied:
    """A card of the board whose head was asked of the clone. `open`: neither archived nor at an end state of its board's cycles;
    `sessions`: the live ones of an open card (held, starting, running), its handler's and its delegations'."""

    card: int
    title: str
    open: bool
    sessions: tuple[SessionView, ...] = ()
    pull_url: str = ""


def tie(t: Topology, cards: Sequence[Tied]) -> dict[str, Tied]:
    """The card each branch is tied to: `t.kept[i]` is the branch the head of `cards[i]` found. Two cards on a branch: the open one, then
    the newest."""
    tied: dict[str, Tied] = {}
    for name, c in zip(t.kept, cards, strict=True):
        if name and (name not in tied or (c.open, c.card) > (tied[name].open, tied[name].card)):
            tied[name] = c
    return tied


def side(b: Branched, c: Tied | None = None) -> Literal["work", "rest"]:
    return "work" if b.worktree or (c is not None and (c.open or c.sessions)) else "rest"


def _worktree(s: WorktreeState | None) -> CloneWorktree | None:
    return None if s is None else CloneWorktree(**vars(s))


def _seen(b: Branched, current: str, c: Tied | None) -> CloneBranch:
    card = {"card": c.card, "card_title": c.title, "pull_url": c.pull_url, "sessions": list(c.sessions)} if c else {}
    return CloneBranch(side=side(b, c), current=b.name == current, **{**vars(b), "state": _worktree(b.state), **card})


def _ranked(seen: Sequence[CloneBranch], tied: Mapping[str, Tied]) -> tuple[list[CloneBranch], list[CloneBranch]]:
    """The drawn branches in the order of the drawing, and the others. `seen` is newest first, and a sort that is stable keeps it inside
    each group; the branch of a finished card is never drawn: it is one of the others, first."""
    done = [b for b in seen if b.card and not tied[b.name].open]
    live = sorted(
        (b for b in seen if b not in done), key=lambda b: (not b.current, not (b.card and tied[b.name].open), not b.worktree)
    )
    return live[:LIMIT], live[LIMIT:] + done


def drawn(t: Topology, cards: Sequence[Tied]) -> list[str]:
    """The names of the branches that are drawn: the choice `read` makes, said before git reads their worktrees (which is what costs)."""
    tied = tie(t, cards)
    return [b.name for b in _ranked([_seen(b, t.current, tied.get(b.name)) for b in t.branches], tied)[0]]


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


def read(
    board: str, board_name: str, repository: str, repositories: Sequence[str], path: str, t: Topology, cards: Sequence[Tied], at: str
) -> CloneTree:
    """The clone's branches in the order of the drawing, the root's worktree and the detached HEADs beside them."""
    tied = tie(t, cards)
    seen = [_seen(b, t.current, tied.get(b.name)) for b in t.branches]
    shown, others = _ranked(seen, tied)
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
        branches=shown,
        others=others,
        at_work=sum(b.side == "work" for b in seen),
        at_rest=sum(b.side == "rest" for b in seen),
        root=_worktree(t.root),
        detached=[CloneDetached(path=d.path, commit=d.commit) for d in t.detached],
    )
