"""tree: the family of a session, assembled. Pure: it is handed what the ledger holds (the sessions below a root, their runs, the
messages told to them) and returns the tree in depth-first order with every message placed.

A **sub-session** is a session whose owner is a session; the **tree** of a session is its root (the highest session of its line, by
owners; a session owned by the Director, a card, a board or `external` is a root) and everything below, archived ones included. A
**link** is not made here: it is a selection of the messages (those between an owner and a session it owns) and of that session's run
results, which the readers (CLI, console) make. What is here is only what the ledger proves: `sender_run` is deduced (the run of the
sender live when the message was said), and a result is never presented as read."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from debussy.kernel.caller import Caller
from debussy.session import model as d
from debussy.session.model import Message, Run, SessionEntry

MAX_SESSIONS = 200  # a tree is cut beyond this many sessions (`partial`)


def word(by: Caller) -> str:
    """A caller as the tree names it: a session by its id, the Director, an engine entry by its name."""
    return by.ref if by.kind == "session" else by.ref or by.kind if by.kind == "engine" else by.kind


@dataclass(frozen=True)
class Branch:
    """A session of the tree and where it hangs: `owner` is the id of the owner session, else the owner as a word (`director`,
    `card:12`); `owner_name` is what to show. `runs` are oldest first."""

    entry: SessionEntry
    depth: int
    owner: str
    owner_name: str
    runs: tuple[Run, ...]


@dataclass(frozen=True)
class Said:
    """A message told to a session of the tree. `sender` is a session id or a word (`director`, an engine entry); `sender_run` is the
    number of the sender's run live at `at` (None for a word, or a sender outside the tree); `run` the number of the run that read it
    (None while pending)."""

    message: Message
    sender: str
    sender_name: str
    sender_run: int | None
    run: int | None


@dataclass(frozen=True)
class Family:
    root: str
    focus: str
    branches: tuple[Branch, ...]
    said: tuple[Said, ...]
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
        owner = s.owner.ref if s.owner.kind == "session" else d.label(s.owner.kind, s.owner.ref)
        branches.append(Branch(s, depth, owner, names.get(owner, owner), tuple(by_session.get(s.id, ()))))
        for c in children.get(s.id, ()):
            walk(c, depth + 1)

    for top in (s for s in sessions if s.id == root):
        walk(top, 0)
    run_n = {r.id: r.n for r in runs}
    said = tuple(
        Said(
            m,
            sender := word(m.by),
            names.get(sender, sender),
            _run_at(by_session.get(sender, ()), m.at) if m.by.kind == "session" else None,
            run_n.get(m.run) if m.run else None,
        )
        for m in messages
        if m.session in seen
    )
    return Family(root, focus, tuple(branches), said, partial)


def _run_at(runs: Sequence[Run], at: str) -> int | None:
    """The number of the run live at `at`: the latest one begun by then, if it had not ended (a session has at most one live run)."""
    begun = [r for r in runs if r.started_at <= at]
    if not begun:
        return None
    last = max(begun, key=lambda r: r.n)
    return last.n if last.ended_at is None or at <= last.ended_at else None
