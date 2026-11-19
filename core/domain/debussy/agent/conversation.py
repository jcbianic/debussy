"""conversation: how a message finds its conversation (pure). A conversation is an assignment named `<prefix>-<id>`, `<prefix>-<id>.2`…:
the Director's with an agent (`talk`, ADR 0050), with a master of the bricks above (`master`, ADR 0039), about an agent with the
instance's master (`agent`). A message goes to the one named (woken even archived), to none if it is new, else to the newest not archived."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from itertools import count
from typing import Protocol

from debussy.kernel.errors import not_found


class Thread(Protocol):
    @property
    def name(self) -> str: ...
    @property
    def archived(self) -> bool: ...


def name(prefix: str, id: str, n: int = 1) -> str:
    """The name of the `n`th conversation `prefix` holds for `id`: `<prefix>-<id>`, `<prefix>-<id>.2`…"""
    return f"{prefix}-{id}" if n == 1 else f"{prefix}-{id}.{n}"


def is_of(thread: str, prefix: str, id: str) -> bool:
    """Whether an assignment named `thread` is a conversation `prefix` holds for `id`."""
    first = name(prefix, id)
    return thread == first or (thread.startswith(f"{first}.") and thread[len(first) + 1 :].isdigit())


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


def free(prefix: str, id: str, threads: Sequence[Thread], taken: Callable[[str], bool]) -> str:
    """The name of a new conversation: the first none of `threads` holds live (an archived one's name is born again) and that is not
    `taken`, live under another owner."""
    return next(n for n in (name(prefix, id, i) for i in count(1)) if all(a.name != n or a.archived for a in threads) and not taken(n))
