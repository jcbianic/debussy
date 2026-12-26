"""conversation: how a message finds its conversation, and how a conversation is named and briefed (pure). A conversation is an assignment
named `<prefix>-<id>`, `<prefix>-<id>.2`…: the Director's with an agent (`talk`, ADR 0050), with a steward of the bricks above (`steward`,
ADR 0039), about an agent with the instance's steward (`agent`). A message goes to the one named (woken even archived), to none if it is
new, else to the newest not archived."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from debussy.kernel.errors import not_found

TALK_TITLE_BRIEF = (
    "Cette conversation porte pour titre la première ligne du message du Directeur, « {title} ». Après ta première "
    "réponse, donne-lui un titre qui dit son sujet, en quelques mots sur une ligne (pour savoir comment : "
    "`debussy session annotate --help`). Ne le fais qu'une fois, et seulement si le titre est encore celui-ci : "
    "n'y reviens pas quand le sujet dérive, et ne remplace jamais un titre que le Directeur a changé."
)


class Thread(Protocol):
    @property
    def name(self) -> str: ...
    @property
    def archived(self) -> bool: ...


def name(prefix: str, id: str, n: int = 1) -> str:
    """The name of the `n`th conversation `prefix` holds for `id`: `<prefix>-<id>`, `<prefix>-<id>.2`…"""
    return f"{prefix}-{id}" if n == 1 else f"{prefix}-{id}.{n}"


def live[T: Thread](threads: Sequence[T]) -> T | None:
    """The conversation a message reaches by default: the first not archived (they come newest first)."""
    return next((a for a in threads if not a.archived), None)


def pick[T: Thread](threads: Sequence[T], named: str, new: bool, whom: str) -> T | None:
    """The conversation a message goes to: none if `new`, the one `named` (archived or not; NOT_FOUND `CONVERSATION` when unknown,
    said to be `whom`'s), else the newest not archived."""
    if new:
        return None
    if named:
        if (found := next((a for a in threads if a.name == named), None)) is None:
            raise not_found("CONVERSATION", f"pas de conversation {named!r} avec {whom}")
        return found
    return live(threads)


def free(prefix: str, id: str, threads: Sequence[Thread]) -> str:
    """The name of a new conversation: the first `prefix` holds none live under (an archived one's name is born again)."""
    return next(n for n in (name(prefix, id, i) for i in range(1, len(threads) + 3)) if all(a.name != n or a.archived for a in threads))


def place(thread: str, ref: str, id: str) -> tuple[str, str]:
    """What a conversation born with `thread` is named on, the prefix and the id `free` makes its name of: held by the owner `ref` (its
    reference; none: the Director), with the agent `id`."""
    subject = thread.removeprefix("about:") if thread.startswith("about:") else ""
    return (
        ("steward", ref)
        if thread == "steward"
        else ("agent", subject)
        if subject
        else ("stage", f"{ref}-{thread.removeprefix('stage-talk:')}")
        if thread.startswith("stage-talk:")
        else ("lot", ref)
        if thread.startswith("lot:")
        else ("talk", f"{ref}-{id}" if ref else id)
    )
