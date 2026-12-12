"""clone: the tree of a board's clone as the Director reads it, pure (card 254): which side a branch is on, which are drawn, in which order.
A branch is *off circuit* when it has a worktree and work in advance on a remote branch that is still there, and no card owns it: not
by its head, not by its name (`card-<n>` and every `card-<n>-…`), not by a worktree in its folder; it is drawn whatever `LIMIT` says, and counted
in neither side. A branch is *at work* when it has a worktree, an open card or a live session, and *at rest* when it has none; at most `LIMIT` are drawn,
the clone's root first, then the branches of an open card, those with a live session, those with a worktree, then the rest, each group
newest first; the branch of a finished card is never drawn, whatever it has; the others are counted, not drawn.

    LIMIT                                 how many branches are drawn
    Tied                                  a card tied to a branch: its number, title, whether it is open, its live sessions, its pull request
    off(topology, cards)                  the names of the branches off circuit, said before git reads their worktrees
    tie(topology, cards)                  the card each branch is tied to: one of those whose ref found it, an open one before a finished one
    drawn(topology, cards)                the names of the branches drawn and of those off circuit, whose worktree is read: the choice, made before the read
    unread(board, state, …)               the view of a clone that was not read: `absent`, `missing` or `mute`
    read(board, topology, cards, …)       the view of a clone that was read: its drawn branches, the others, what is at work and at rest
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from debussy.card import model as d
from debussy.card.views import ArmablePull, CloneBranch, CloneDetached, CloneTree, CloneWorktree
from debussy.git import Branched, Ref, Topology, WorktreeState, claimed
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
    home: str = ""  # the card's folder (`Worksites.home`), empty for none: a worktree in it is the card's


def off(t: Topology, cards: Sequence[Tied]) -> list[str]:
    """The branches off circuit, newest first: a worktree, a remote branch still followed (any: `origin/main` too, but never a deleted one
    nor none, which cannot tell a squash merge from live work) and work in advance, owned by no card: neither tied to one, nor named by
    one (`card-<n>` and all its `card-<n>-…`, which git says), nor checked out in a card's folder."""
    tied = tie(t, cards)
    named = claimed([Ref(d.branch(c.card), prefix=True) for c in cards], [b.name for b in t.branches])
    homes = [c.home.rstrip("/") + "/" for c in cards if c.home]  # a folder and what is under it, never a sibling that shares its prefix
    return [
        b.name
        for b in t.branches
        if b.worktree and b.upstream and not b.gone and b.ahead > 0
        and b.name not in tied and b.name not in named
        and not any(f"{b.worktree}/".startswith(h) for h in homes)
    ]  # fmt: skip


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


def _alert(trees: Sequence[CloneWorktree | None]) -> bool:
    """A worktree that is gone, in conflict or in a rebase or a merge asks for a look; modified files, or a worktree git did not answer in, do not (git mute for the whole clone is the caller's `alert`)."""
    return any(w is not None and (w.missing or w.conflict or bool(w.operation)) for w in trees)


def _seen(b: Branched, current: str, c: Tied | None) -> CloneBranch:
    card = {"card": c.card, "card_title": c.title, "pull_url": c.pull_url, "sessions": list(c.sessions)} if c else {}
    return CloneBranch(side=side(b, c), current=b.name == current, **{**vars(b), "state": _worktree(b.state), **card})


def _ranked(seen: Sequence[CloneBranch], tied: Mapping[str, Tied]) -> tuple[list[CloneBranch], list[CloneBranch]]:
    """The drawn branches in the order of the drawing, and the others. `seen` is newest first, and a sort that is stable keeps it inside
    each group; the branch of a finished card is never drawn: it is one of the others, first."""
    done = [b for b in seen if b.card and not tied[b.name].open]
    live = sorted((b for b in seen if b not in done), key=lambda b: (not b.current, not (b.card and tied[b.name].open), not b.worktree))
    return live[:LIMIT], live[LIMIT:] + done


def _circuit(t: Topology, cards: Sequence[Tied]) -> tuple[list[CloneBranch], list[CloneBranch], dict[str, Tied]]:
    """The branches in the circuit (`_seen`) and those off it, each newest first, and the cards they are tied to."""
    tied, out = tie(t, cards), set(off(t, cards))
    seen = [_seen(b, t.current, tied.get(b.name)) for b in t.branches]
    return [b for b in seen if b.name not in out], [b for b in seen if b.name in out], tied


def drawn(t: Topology, cards: Sequence[Tied]) -> list[str]:
    """The names of the branches that are drawn, and all those off circuit: the choice `read` makes, said before git reads their worktrees
    (which is what costs, a `status` each: bounded by the rule of the group)."""
    seen, out, tied = _circuit(t, cards)
    return [b.name for b in [*_ranked(seen, tied)[0], *out]]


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
        board=board,
        board_name=board_name,
        repository=repository,
        repositories=list(repositories),
        path=path,
        state=state,
        read_at=at,
        alert=state == "mute",
    )


def read(
    board: str,
    board_name: str,
    repository: str,
    repositories: Sequence[str],
    path: str,
    t: Topology,
    cards: Sequence[Tied],
    at: str,
    pulls: Mapping[str, ArmablePull] = {},
    pulls_why: str = "",
) -> CloneTree:
    """The clone's branches in the order of the drawing, the root's worktree and the detached HEADs beside them, and the group off circuit
    (the branches with a pull request, `pulls` by branch, first). `pulls_why`: why GitHub did not say them, when it did not."""
    seen, out, tied = _circuit(t, cards)
    shown, others = _ranked(seen, tied)
    off_ = sorted((b.model_copy(update={"armable": pulls.get(b.name)}) for b in out), key=lambda b: b.armable is None)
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
        off=off_,
        pulls_why=pulls_why,
        at_work=sum(b.side == "work" for b in seen),
        at_rest=sum(b.side == "rest" for b in seen),
        root=_worktree(t.root),
        detached=[CloneDetached(path=d.path, commit=d.commit) for d in t.detached],
        alert=_alert([_worktree(t.root), *(b.state for b in shown)]),
    )
