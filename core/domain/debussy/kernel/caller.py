"""caller: who asks, as declared, never proven. Shared by every brick: a session, a card or a board is acted on by the same three.

The `director` is the human (the console, a terminal outside any session); a `session` is one of Debussy's sessions speaking (`ref`
is its id, so a name freed by archiving never points elsewhere); the `engine` is Debussy itself or an extension (`ref` names which
entry). A brick records the caller as its *requester* and derives a message's sender from it, never from what the caller claims.

Declared, never proven (ADR 0018): the gateway acts as the director for whoever presents the Director's key (ADR 0027), a file a
session can read; the CLI believes DEBUSSY_SESSION_ID; and a session runs as the director's OS user, so it may be anyone. A right that
rests on the caller (`NOT_YOURS`, `DIRECTOR_ONLY`) guards an honest party against a mistake, never Debussy against a hostile one; no
right is written or shown as a security boundary.

A **party** is anyone a brick shows: a caller, a session's owner, a message's sender. Every brick renders one the same way, `key` (what a
link follows and a filter matches) and `shown` (what a person reads).

An **owner** is who something of a brick is for, as one text, `<kind>:<ref>` (`ticket:12`): `Owner` is its two halves, `pair` cuts the
text of one that always has both. The brick that keeps an owner says which kinds it takes (its own `parse_owner`); the shape is here,
once, because the brick that is given another's owner keeps it and never reads into it (ADR 0016)."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, Protocol

type CallerKind = Literal["director", "session", "engine"]


@dataclass(frozen=True)
class Caller:
    kind: CallerKind = "director"
    ref: str = ""


DIRECTOR = Caller("director")


def engine(entry: str) -> Caller:
    return Caller("engine", entry)


KIND = re.compile(r"[a-z][a-z0-9-]{0,31}")  # a kind's word: an owner's, and the words the bricks shape alike (a role, a template)
OWNED = re.compile(r"[a-z][a-z0-9_-]*:\S+")  # an owner that always has both halves: `<kind>:<ref>`


@dataclass(frozen=True)
class Owner:
    """Who something is for, fixed at its birth: the Director (`ref` empty), or `<kind>:<ref>`, something the brick that keeps it knows
    (a session's id, an assignment's) or something of another brick, kept as it was given."""

    kind: str = "director"
    ref: str = ""


OF_THE_DIRECTOR = Owner()


def pair(owner: str) -> tuple[str, str]:
    """An owner's kind and ref, the two columns a table keeps it in; anything but `<kind>:<ref>` is a mistake of its caller."""
    if not OWNED.fullmatch(owner):
        raise ValueError(f"an owner is `<kind>:<ref>`, not {owner!r}")
    kind, _, ref = owner.partition(":")
    return kind, ref


class Party(Protocol):
    """Anything with a kind and a ref: a `Caller`, a session's `Owner`."""

    @property
    def kind(self) -> str: ...
    @property
    def ref(self) -> str: ...


def key(p: Party) -> str:
    """A party as one word, the one every view gives and a link follows: a session by its id (a name is freed by archiving, an id
    never), `director`, `external`, an engine entry (`engine:sweep`), something of another brick as it was given (`ticket:12`)."""
    if p.kind == "session":
        return p.ref
    return f"{p.kind}:{p.ref}" if p.ref else p.kind


def shown(p: Party, names: Mapping[str, str]) -> str:
    """A party for a person: a session by its name (`names` maps ids to names; its id when the name is not known), else its key."""
    return names.get(p.ref, p.ref) if p.kind == "session" else key(p)
