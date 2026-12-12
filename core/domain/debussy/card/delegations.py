"""delegations: which delegation of a card the block at the end of its conversation shows, and in what state. Pure: it is handed what the
registry holds of a delegation's last run and of its owner's runs, and answers a word.

    running      its last run goes, or its session is held (a run cut by the quota or the machine's sleep waits to be resumed: it is at work)
    done         its last run ended well, ended at `E`, and no run of its owner began at `E` or after: the owner has not read the result
    failed       the same, its last run failed, was lost or was stopped
    (empty)      not shown: it has no run, or its owner took the hand back (a run of it began at `E` or after), the end included"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Literal

type Presence = Literal["running", "done", "failed", ""]

FAILED = ("failed", "lost", "stopped")


def presence(status: str, live: bool, started: str, ended: str | None, owner_runs: Iterable[str]) -> Presence:
    """`status`, `live`: those of the delegation's session; `started`, `ended`: the dates of its last run (`started` empty: it had none); `owner_runs`: when
    each session of its owner last began a run (a date; empty when it had none)."""
    if not started:
        return ""
    if live or status == "held":
        return "running"
    if ended is None or any(o and o >= ended for o in owner_runs):
        return ""
    return "failed" if status in FAILED else "done"


def in_tree_order[T](lines: Iterable[T], key: Callable[[T], str], by: Callable[[T], str]) -> list[T]:
    """`lines` (in the order they were given) with each delegation right after the one that gave it, its own in the order they were given too; a delegation
    whose giver is not among `lines` stands where its date puts it."""
    lines = list(lines)
    shown = {key(x) for x in lines}

    def under(x: T) -> list[T]:
        return [y for c in lines if by(c) == key(x) for y in (c, *under(c))]

    return [y for x in lines if by(x) not in shown for y in (x, *under(x))]


def waits_for(state: str, children: Iterable[tuple[str, str]]) -> str:
    """Whom a delegation waits for: itself over (`state` is not `running`), the name of its first delegate that has not failed, else nothing.
    `children`: the `(name, state)` of the delegations it gave, shown."""
    if state == "running":
        return ""
    return next((name for name, st in children if st != "failed"), "")
