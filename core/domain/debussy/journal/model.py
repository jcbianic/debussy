"""model: the words of the module Journal (ADR 0062). Nothing here touches a file, a process or the ledger.

A **journal** is the ordered, append-only list of what happened to an owner, which the module knows only as an opaque `<kind>:<ref>`
(ADR 0016). Each of its lines is an `Entry`: when, who (declared, never proven), what kind, its text, its data and the owner's state
when it was written, all kept as given and never read here: what a kind means, and what its data says, are the owner's words. Its
**place** (`id`) is its number in one sequence shared by every journal, so the lines of two owners, or of an owner and what names
them, are ordered against each other: the order a reader judges on, never the clock. A line is written once and never rewritten nor
removed."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from debussy.kernel.caller import DIRECTOR, Caller, director

OWNER = re.compile(r"[a-z][a-z0-9_-]*:\S+")  # an owner: `<kind>:<ref>`


@dataclass(frozen=True)
class Entry:
    """One line of a journal: its owner (`<kind>:<ref>`), when, who, what kind (the owner's word), its text, its place (`id`: None until
    it is written), its data as the owner gives it (`dict[str, str]`, kept as JSON) and the state the owner was at when it was written
    (its word, opaque; empty for an owner with no states)."""

    owner: str
    at: str
    actor: Caller
    kind: str
    text: str = ""
    id: int | None = None
    data: dict[str, str] = field(default_factory=dict)
    state: str = ""


def owner_of(owner: str) -> tuple[str, str]:
    """An owner's kind and ref; anything but `<kind>:<ref>` is a mistake of its caller."""
    if not OWNER.fullmatch(owner):
        raise ValueError(f"an owner is `<kind>:<ref>`, not {owner!r}")
    kind, _, ref = owner.partition(":")
    return kind, ref


def actor_of(text: str) -> Caller:
    """An actor from its key (`kernel.caller.key`): `director`, `director:<login>`, `engine` or `engine:<entry>`, else a session's id."""
    k = text.strip()
    if k == "director":
        return DIRECTOR
    if k.startswith("director:"):
        return director(k.removeprefix("director:"))
    if k == "engine" or k.startswith("engine:"):
        return Caller("engine", k.removeprefix("engine").removeprefix(":"))
    return Caller("session", k)
