"""caller: who asks, as declared, never proven. Shared by every brick: a session, a card or a board is acted on by the same three.

The `director` is the human (the console, a terminal); a `session` is one of Debussy's sessions speaking (its id: a name is freed by closing and reused, an id never is); the `engine` is
Debussy itself or an extension (`entry` names which). A message's sender is derived from the caller, never claimed."""

from __future__ import annotations

from dataclasses import dataclass

CALLER_KINDS = ("director", "session", "engine")


@dataclass(frozen=True)
class Caller:
    kind: str = "director"
    session: str = ""
    entry: str = ""

    def __post_init__(self):
        if self.kind not in CALLER_KINDS:
            raise ValueError(f"caller kind: one of {'|'.join(CALLER_KINDS)}, not {self.kind!r}")

    @property
    def sender(self) -> str:
        """What a message carries as its sender, derived from the caller."""
        return {"director": "director", "session": self.session, "engine": self.entry or "engine"}[self.kind]


DIRECTOR = Caller("director")


def engine(entry: str) -> Caller:
    return Caller("engine", entry=entry)
