"""clone: the tree of a board's clone as the Director reads it, pure (card 254): which side a branch is on, which are drawn, in which order.
A branch is *off circuit* when it has a worktree and work in advance on a remote branch that is still there, and no card owns it: not
by its head, not by its name (`card-<n>` and every `card-<n>-…`), not by a worktree in its folder; it is drawn whatever `LIMIT` says, and counted
in neither side. A branch is *at work* when its card is open or has a live session, or when it has a worktree and no card, or is the clone's root; it is *spent*
(card 554: *à nettoyer*) when it has a worktree, a finished card and no live session on it, the root never; it is *at rest* otherwise. At most
`LIMIT` are drawn, the clone's root first, then the branches of an open card, those with a worktree, then the rest, each group newest first; a
spent branch is never drawn, nor a branch at rest of a finished card; they are counted, the first ones listed apart.

    LIMIT                                 how many branches are drawn
    Tied                                  a card tied to a branch: its number, title, whether it is open, its live sessions, its pull request
    off(topology, cards)                  the names of the branches off circuit, said before git reads their worktrees
    own(topology, cards)                  the card that owns each branch: by its head (one of those whose ref found it, an open one before a finished one), by its name (`card-<n>…`), by its folder
    stays(c, state, cwds)                 why the worktree of a spent branch is kept, empty when it may go (`undelivered`, `occupied`, then what git says of it)
    TIDY_BUDGET                           the seconds after which a tidy starts no more removals: the rest is left, said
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
TIDY_BUDGET = 120.0  # card 554: no removal starts after this many seconds of one gesture (a hypothesis, to measure at the first real one)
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
    delivered: bool = False  # the card is at an end state whose outcome is `success`, whatever the state is called


def off(t: Topology, cards: Sequence[Tied]) -> list[str]:
    """The branches off circuit, newest first: a worktree, a remote branch still followed (any: `origin/main` too, but never a deleted one
    nor none, which cannot tell a squash merge from live work) and work in advance, owned by no card: neither tied to one, nor named by
    one (`card-<n>` and all its `card-<n>-…`, which git says), nor checked out in a card's folder."""
    owned = own(t, cards)
    return [b.name for b in t.branches if b.worktree and b.upstream and not b.gone and b.ahead > 0 and b.name not in owned]


def _headed(t: Topology, cards: Sequence[Tied]) -> dict[str, Tied]:
    """The card each branch is the head of: `t.kept[i]` is the branch the head of `cards[i]` found. Two cards on a branch: the open one, then
    the newest."""
    tied: dict[str, Tied] = {}
    for name, c in zip(t.kept, cards, strict=True):
        if name and (name not in tied or (c.open, c.card) > (tied[name].open, tied[name].card)):
            tied[name] = c
    return tied


def own(t: Topology, cards: Sequence[Tied]) -> dict[str, Tied]:
    """The card that owns each branch, by its head first (see `_headed`), then by its name (`card-<n>` and every `card-<n>-…`, which git says,
    never `card-<n>0`), then by its folder (a worktree in a card's folder, never in a sibling that shares its prefix); the folder of an open card wins over the name of a finished one. A branch no card owns is
    not in the answer. Two cards on a branch at the same step: the open one, then the newest."""
    headed = _headed(t, cards)
    ranked = sorted(cards, key=lambda c: (c.open, c.card), reverse=True)
    names = [b.name for b in t.branches]
    named: dict[str, Tied] = {}
    for c in ranked:
        for name in claimed([Ref(d.branch(c.card), prefix=True)], names):
            named.setdefault(name, c)
    housed: dict[str, Tied] = {}
    for c in ranked:
        if c.home:
            for b in t.branches:
                if b.worktree and f"{b.worktree}/".startswith(c.home.rstrip("/") + "/"):
                    housed.setdefault(b.name, c)
    owned: dict[str, Tied] = {}
    for name in names:
        said = headed.get(name) or named.get(name)  # the head, then the name
        held = housed.get(name)
        # but an open card that holds the folder keeps the branch a finished card's head or name would take from it (card 554, criterion 7)
        won = held if held and held.open and not (said and said.open) else said or held
        if won:
            owned[name] = won
    return owned


def stays(c: Tied, state: WorktreeState | None = None, cwds: Sequence[str] = ()) -> str:
    """Why the worktree of a spent branch is kept, empty when it may go. The reasons, in the order they are tried: `undelivered` (its card
    was closed without delivery), `occupied` (a live session was launched in the worktree or below it, `cwds`, paths resolved by the caller;
    a session at the clone's root, or in a sibling that shares the prefix, holds nothing), then what git says of it once read (`state`):
    `missing`, `mute` (git did not answer), `rebase`, `merge`, `conflict`, `modified` (files changed, untracked ones too). Without `state`
    only the card speaks (`undelivered`). Pure."""
    if not c.delivered:
        return "undelivered"
    if state is None:
        return ""
    if any(w == state.path or w.startswith(state.path.rstrip("/") + "/") for w in cwds):
        return "occupied"
    if state.missing:
        return "missing"
    if not state.answered:
        return "mute"
    if state.operation:
        return state.operation
    if state.conflict:
        return "conflict"
    return "modified" if state.modified else ""


def side(b: Branched, c: Tied | None = None, current: bool = False) -> Literal["work", "spent", "rest"]:
    if c is not None and (c.open or c.sessions):
        return "work"
    if b.worktree:
        return "work" if c is None or current else "spent"
    return "rest"


def _worktree(s: WorktreeState | None) -> CloneWorktree | None:
    return None if s is None else CloneWorktree(**vars(s))


def _alert(trees: Sequence[CloneWorktree | None]) -> bool:
    """A worktree that is gone, in conflict or in a rebase or a merge asks for a look; modified files, or a worktree git did not answer in, do not (git mute for the whole clone is the caller's `alert`)."""
    return any(w is not None and (w.missing or w.conflict or bool(w.operation)) for w in trees)


def _seen(b: Branched, current: str, c: Tied | None, head: bool) -> CloneBranch:
    """A branch with the card that owns it; its sessions and its pull request are on the head alone, so that a card's are drawn once."""
    card = {"card": c.card, "card_title": c.title} if c else {}
    if c and head:
        card |= {"pull_url": c.pull_url, "sessions": list(c.sessions)}
    kept: Literal["", "undelivered"] = (
        "undelivered" if c and side(b, c, b.name == current) == "spent" and stays(c) else ""
    )  # read: the card alone speaks
    return CloneBranch(
        side=side(b, c, b.name == current), current=b.name == current, stays=kept, **{**vars(b), "state": _worktree(b.state), **card}
    )


def _ranked(seen: Sequence[CloneBranch], tied: Mapping[str, Tied]) -> tuple[list[CloneBranch], list[CloneBranch]]:
    """The drawn branches in the order of the drawing, and the others. `seen` is newest first, and a sort that is stable keeps it inside
    each group; a spent branch is never drawn and is in neither list, and a branch at rest of a finished card is one of the others, first."""
    done = [b for b in seen if b.side == "rest" and b.card and not tied[b.name].open]
    live = sorted(
        (b for b in seen if b.side != "spent" and b not in done),
        key=lambda b: (not b.current, not (b.card and tied[b.name].open), not b.worktree),
    )
    return live[:LIMIT], live[LIMIT:] + done


def _circuit(t: Topology, cards: Sequence[Tied]) -> tuple[list[CloneBranch], list[CloneBranch], dict[str, Tied]]:
    """The branches in the circuit (`_seen`) and those off it, each newest first, and the cards that own them."""
    owned, heads, out = own(t, cards), _headed(t, cards), set(off(t, cards))
    seen = [_seen(b, t.current, owned.get(b.name), b.name in heads) for b in t.branches]
    return [b for b in seen if b.name not in out], [b for b in seen if b.name in out], owned


def drawn(t: Topology, cards: Sequence[Tied]) -> list[str]:
    """The names of the branches that are drawn, and all those off circuit: the choice `read` makes, said before git reads their worktrees
    (which is what costs, a `status` each: bounded by the rule of the group; a spent branch is never read)."""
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
        spent=[b for b in seen if b.side == "spent"],
        pulls_why=pulls_why,
        at_work=sum(b.side == "work" for b in seen),
        at_spent=sum(b.side == "spent" for b in seen),
        at_rest=sum(b.side == "rest" for b in seen),
        root=_worktree(t.root),
        detached=[CloneDetached(path=d.path, commit=d.commit) for d in t.detached],
        alert=_alert([_worktree(t.root), *(b.state for b in shown)]),
    )
