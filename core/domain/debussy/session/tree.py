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

from debussy.kernel.caller import key, shown
from debussy.session.model import LIVE, Message, Run, SessionEntry
from debussy.session.views import Tree, TreeCounts, TreeLink, TreeLinkStep, TreeMessage, TreeNode, TreeRun

MAX_SESSIONS = 200  # a tree is cut beyond this many sessions (`partial`)


def assemble(
    focus: str,
    root: str,
    sessions: Sequence[SessionEntry],
    runs: Sequence[Run],
    messages: Sequence[Message],
    names: Mapping[str, str],
    *,
    partial: bool = False,
    under: Mapping[str, str] = {},
) -> Tree:
    """The tree under `root`, `focus` being the session asked for. `names` maps a session id to its name, for the owners and the
    senders; an id it does not know is shown as it is. `under` draws a session below another, whoever owns it (a brick above says
    where): a session's parent is its owner when that is a session, else `under`'s; one whose parent is not in the tree is left out."""
    parent = {s.id: _parent(s, under) for s in sessions}
    by_session: dict[str, list[Run]] = {}
    for r in sorted(runs, key=lambda r: (r.session, r.n)):
        by_session.setdefault(r.session, []).append(r)
    present = {s.id for s in sessions}
    children: dict[str, list[SessionEntry]] = {}
    for s in sorted(sessions, key=lambda s: (s.started_at, s.id)):
        if (up := parent[s.id]) in present and s.id != root:
            children.setdefault(up, []).append(s)
    order: list[tuple[SessionEntry, int]] = []  # depth first
    seen: set[str] = set()

    def walk(s: SessionEntry, depth: int) -> None:
        if s.id not in seen:
            seen.add(s.id)
            order.append((s, depth))
            for c in children.get(s.id, ()):
                walk(c, depth + 1)

    for top in (s for s in sessions if s.id == root):
        walk(top, 0)
    # The links, in the tree's order: one per sub-session whose owner is in the tree.
    ends = [(parent[s.id], s.id) for s, depth in order if depth > 0]
    link_of = {frozenset(pair): i for i, pair in enumerate(ends)}
    run_n = {r.id: r.n for r in runs}
    said = [
        TreeMessage(
            id=m.id or 0,
            at=m.at,
            sender=key(m.by),
            sender_name=shown(m.by, names),
            sender_run=_run_at(by_session.get(m.by.ref, ()), m.at) if m.by.kind == "session" else None,
            session=m.session,
            run=run_n.get(m.run) if m.run else None,
            state=m.state,
            delivered_at=m.delivered_at,
            body=m.body,
            link=link_of.get(frozenset((m.by.ref, m.session))) if m.by.kind == "session" and m.by.ref != m.session else None,
        )
        for m in messages
        if m.session in seen
    ]
    below = _subtree_costs(order, children)
    nodes = [
        TreeNode(
            id=s.id,
            name=s.name,
            label=names.get(s.id, s.name),
            title=s.title,
            role=s.role,
            status=s.status,
            archived=s.archived,
            owner=key(s.owner),
            owner_name=shown(s.owner, names),
            depth=depth,
            started_at=s.started_at,
            ended_at=s.ended_at,
            cost_usd=s.cost_usd,
            tree_cost_usd=below[s.id],
            runs=[TreeRun.model_validate(r) for r in by_session.get(s.id, ())],
            link=link_of[frozenset((parent[s.id], s.id))] if depth > 0 else None,
        )
        for s, depth in order
    ]
    links = [_link(owner, names.get(owner, owner), sub, said, by_session.get(sub, ()), i) for i, (owner, sub) in enumerate(ends)]
    counts = TreeCounts(
        sessions=len(nodes),
        runs=sum(len(n.runs) for n in nodes),
        running=sum(n.status in LIVE for n in nodes),
        cost_usd=sum(n.cost_usd for n in nodes),
    )
    return Tree(root=root, focus=focus, sessions=nodes, messages=said, links=links, counts=counts, partial=partial)


def _parent(s: SessionEntry, under: Mapping[str, str]) -> str:
    """The session `s` is drawn below: its owner if that is a session, else where `under` puts it ("": nowhere)."""
    return s.owner.ref if s.owner.kind == "session" else under.get(s.id, "")


def _subtree_costs(order: Sequence[tuple[SessionEntry, int]], children: Mapping[str, Sequence[SessionEntry]]) -> dict[str, float]:
    """What each session of the tree and everything below it cost: its own cost and its sub-sessions' (the depth-first order, read
    backwards, meets every child before its owner)."""
    total: dict[str, float] = {}
    for s, _ in reversed(order):
        total[s.id] = s.cost_usd + sum(total[c.id] for c in children.get(s.id, ()) if c.id in total)
    return total


def _link(owner: str, owner_name: str, sub: str, said: Sequence[TreeMessage], runs: Sequence[Run], index: int) -> TreeLink:
    """A link's steps in order of time (a message before a result said at the same second), and its counts."""
    told = [m for m in said if m.link == index]
    results = [r for r in runs if r.ended_at is not None and r.result]
    steps = sorted(
        [(m.at, 0, k, TreeLinkStep(at=m.at, message=m.id)) for k, m in enumerate(told)]
        + [(r.ended_at or "", 1, r.n, TreeLinkStep(at=r.ended_at or "", run=r.n)) for r in results],
        key=lambda t: t[:3],
    )
    down = sum(m.sender == owner for m in told)
    return TreeLink(
        owner=owner, owner_name=owner_name, session=sub, steps=[t[3] for t in steps], down=down, up=len(told) - down, results=len(results)
    )


def _run_at(runs: Sequence[Run], at: str) -> int | None:
    """The number of the run live at `at`: the latest one begun by then, if it had not ended (a session has at most one live run)."""
    begun = [r for r in runs if r.started_at <= at]
    if not begun:
        return None
    last = max(begun, key=lambda r: r.n)
    return last.n if last.ended_at is None or at <= last.ended_at else None
