"""caller: who asks, as declared, never proven. Shared by every brick: a session, a card or a board is acted on by the same three.

The `director` is the human (the console, a terminal outside any session); a `session` is one of Debussy's sessions speaking (`ref`
is its id, so a name freed by archiving never points elsewhere); the `engine` is Debussy itself or an extension (`ref` names which
entry). A brick records the caller as its *requester* and derives a message's sender from it, never from what the caller claims."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

type CallerKind = Literal["director", "session", "engine"]


@dataclass(frozen=True)
class Caller:
    kind: CallerKind = "director"
    ref: str = ""


DIRECTOR = Caller("director")


def engine(entry: str) -> Caller:
    return Caller("engine", entry)
