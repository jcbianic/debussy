"""delegations: which delegation of a card the block at the end of its conversation shows, and in what state. Pure: it is handed what the
registry holds of a delegation's last run and of its owner's runs, and answers a word.

    running      its last run goes
    done         its last run ended well, ended at `E`, and no run of its owner began at `E` or after: the owner has not read the result
    failed       the same, its last run failed, was lost or was stopped
    (empty)      not shown: it has no run, or its owner took the hand back (a run of it began at `E` or after), the end included"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Literal

type Presence = Literal["running", "done", "failed", ""]

FAILED = ("failed", "lost", "stopped")


def presence(status: str, live: bool, started: str, ended: str | None, owner_runs: Iterable[str]) -> Presence:
    """`status`, `live`: those of the delegation's session; `started`, `ended`: the dates of its last run (`started` empty: it had none); `owner_runs`: when
    each session of its owner last began a run (a date; empty when it had none)."""
    if not started:
        return ""
    if live:
        return "running"
    if ended is None or any(o and o >= ended for o in owner_runs):
        return ""
    return "failed" if status in FAILED else "done"
