"""tree: the family of a session, assembled. Pure: it is handed what the ledger holds (the sessions below a root, their runs, the
messages told to them) and returns the tree in depth-first order with every message placed, and its links.

A **sub-session** is a session whose owner is a session; the **tree** of a session is its root (the highest session of its line, by
owners; a session owned by the Director, by `external` or by something of another brick is a root) and everything below, archived
ones included. A **link** is what a sub-session and its owner said to each other: every message from one to the other, both ways,
and the results of the sub-session's runs, in order. The links are made here, once, so that every reader (the CLI, the console)
shows the same ones. What is here is only what the ledger proves: `sender_run` is deduced (the run of the sender live when the
message was said), and a result is never presented as read."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from debussy.session import model as d
from debussy.session.model import Message, Run, SessionEntry

MAX_SESSIONS = 200  # a tree is cut beyond this many sessions (`partial`)


@dataclass(frozen=True)
class Branch:
    """A session of the tree and where it hangs: `owner` is its owner's key (`model.key`: the owner session's id, `director`…);
    `owner_name` is what to show. `runs` are oldest first. `link` is the index of the link to its owner, when its owner is in the tree."""

    entry: SessionEntry
    depth: int
    owner: str
    owner_name: str
    runs: tuple[Run, ...]
    link: int | None = None


@dataclass(frozen=True)
class Said:
    """A message told to a session of the tree. `sender` is its sender's key (`model.key`); `sender_run` is the number of the sender's
    run live at `at` (None for a sender that is not a session, or outside the tree); `run` the number of the run that read it (None
    while pending); `link` the index of the link it belongs to, None for a message said outside any link (the Director, a sister,
    someone outside the tree)."""

    message: Message
    sender: str
    sender_name: str
    sender_run: int | None
    run: int | None
    link: int | None = None


@dataclass(frozen=True)
class LinkStep:
    """One step of a link, in order: a message (`message`: its id) or the result of a run of the sub-session (`run`: its number)."""

    at: str
    message: int | None = None
    run: int | None = None


@dataclass(frozen=True)
class Link:
    """A sub-session (`session`) and its owner (`owner`, a session of the tree): what they said, in order, and the counts: `down` the
    messages from the owner, `up` those to it, `results` the sub-session's runs that ended with a result."""

    owner: str
    session: str
    steps: tuple[LinkStep, ...]
    down: int
    up: int
    results: int


@dataclass(frozen=True)
class Family:
    root: str
    focus: str
    branches: tuple[Branch, ...]
    said: tuple[Said, ...]
    links: tuple[Link, ...]
    partial: bool


def assemble(
    focus: str,
    root: str,
    sessions: Sequence[SessionEntry],
    runs: Sequence[Run],
    messages: Sequence[Message],
    names: Mapping[str, str],
    *,
    partial: bool = False,
) -> Family:
    """The tree under `root`, `focus` being the session asked for. `names` maps a session id to its name, for the owners and the
    senders; an id it does not know is shown as it is."""
    by_session: dict[str, list[Run]] = {}
    for r in sorted(runs, key=lambda r: (r.session, r.n)):
        by_session.setdefault(r.session, []).append(r)
    present = {s.id for s in sessions}
    children: dict[str, list[SessionEntry]] = {}
    for s in sorted(sessions, key=lambda s: (s.started_at, s.id)):
        if s.owner.kind == "session" and s.owner.ref in present and s.id != root:
            children.setdefault(s.owner.ref, []).append(s)
    branches: list[Branch] = []
    seen: set[str] = set()

    def walk(s: SessionEntry, depth: int) -> None:
        if s.id in seen:
            return
        seen.add(s.id)
        owner = d.key(s.owner)
        branches.append(Branch(s, depth, owner, d.shown(s.owner, names), tuple(by_session.get(s.id, ()))))
        for c in children.get(s.id, ()):
            walk(c, depth + 1)

    for top in (s for s in sessions if s.id == root):
        walk(top, 0)
    # The links, in the tree's order: one per sub-session whose owner is in the tree.
    ends = [(b.entry.owner.ref, b.entry.id) for b in branches if b.depth > 0]
    link_of = {frozenset(pair): i for i, pair in enumerate(ends)}
    branches = [replace(b, link=link_of[frozenset((b.entry.owner.ref, b.entry.id))]) if b.depth > 0 else b for b in branches]
    run_n = {r.id: r.n for r in runs}
    said = tuple(
        Said(
            m,
            d.key(m.by),
            d.shown(m.by, names),
            _run_at(by_session.get(m.by.ref, ()), m.at) if m.by.kind == "session" else None,
            run_n.get(m.run) if m.run else None,
            link_of.get(frozenset((m.by.ref, m.session))) if m.by.kind == "session" and m.by.ref != m.session else None,
        )
        for m in messages
        if m.session in seen
    )
    links = tuple(_link(owner, sub, said, by_session.get(sub, ()), i) for i, (owner, sub) in enumerate(ends))
    return Family(root, focus, tuple(branches), said, links, partial)


def _link(owner: str, sub: str, said: Sequence[Said], runs: Sequence[Run], index: int) -> Link:
    """A link's steps in order of time (a message before a result said at the same second), and its counts."""
    told = [x for x in said if x.link == index]
    results = [r for r in runs if r.ended_at is not None and r.result]
    steps = sorted(
        [(x.message.at, 0, k, LinkStep(x.message.at, message=x.message.id)) for k, x in enumerate(told)]
        + [(r.ended_at or "", 1, r.n, LinkStep(r.ended_at or "", run=r.n)) for r in results],
        key=lambda t: t[:3],
    )
    down = sum(x.message.by.ref == owner for x in told)
    return Link(owner, sub, tuple(t[3] for t in steps), down, len(told) - down, len(results))


def _run_at(runs: Sequence[Run], at: str) -> int | None:
    """The number of the run live at `at`: the latest one begun by then, if it had not ended (a session has at most one live run)."""
    begun = [r for r in runs if r.started_at <= at]
    if not begun:
        return None
    last = max(begun, key=lambda r: r.n)
    return last.n if last.ended_at is None or at <= last.ended_at else None
