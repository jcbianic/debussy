"""session: the words and the pure rules of the session domain.

A **session** is a Claude Code session: its uuid is the key, its `name` the handle callers use. A **run** is one execution of
it (one `claude -p`), numbered from 1. A **message** is something told to a session and not yet read by a run. The ledger
records them with who asked (a `Caller`, declared, never proven). Nothing here touches a file or a process.

Status and closure are two things. A session's `status` is the roll-up of its runs (`held` when it has none yet: a held start
waits for its first message to be delivered). Closure is separate: `closed_at` set means the session is closed, whatever its
last run was, and its name is free again."""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from typing import Optional, Sequence

RUN_STATUSES = ("starting", "running", "done", "failed", "stopped", "lost")
LIVE = ("starting", "running")
ENDED = ("done", "failed", "stopped", "lost")
SESSION_STATUSES = ("held", *RUN_STATUSES)
MESSAGE_STATES = ("pending", "delivered")
CALLER_KINDS = ("director", "session", "engine")
NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")


EFFORTS = ("low", "medium", "high", "xhigh", "max")   # Claude Code's `--effort`; empty is Claude's own default


def valid_effort(effort: str) -> bool:
    return effort == "" or effort in EFFORTS


def valid_name(name: str) -> bool:
    return NAME.fullmatch(name) is not None


@dataclass(frozen=True)
class Caller:
    """Who asked, as declared: the `director` (console, a terminal), a `session` (its name), or the `engine` (an entry)."""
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


def engine(entry: str) -> Caller:
    return Caller("engine", entry=entry)


@dataclass(frozen=True)
class Run:
    id: str
    session: str
    n: int
    status: str
    started_at: str
    requested_by: Caller = Caller()
    ended_at: Optional[str] = None
    cost_usd: Optional[float] = None
    turns: Optional[int] = None
    result: str = ""
    pid: Optional[int] = None
    exit_code: Optional[int] = None
    transcript: Optional[str] = None

    def __post_init__(self):
        if self.status not in RUN_STATUSES:
            raise ValueError(f"run status: one of {'|'.join(RUN_STATUSES)}, not {self.status!r}")

    @property
    def live(self) -> bool:
        return self.status in LIVE


@dataclass(frozen=True)
class SessionEntry:
    """A session as the ledger holds it. `status`, `ended_at` and `cost_usd` are the roll-up of its runs (`rollup`);
    `closed_at` is the closure. `name` is unique among the sessions not closed. `owner` is who created it (declared, never proven);
    `thread` is the line of work it belongs to (free text, may be empty)."""
    id: str
    name: str
    status: str
    started_at: str
    cwd: str = ""
    model: str = ""
    thread: str = ""
    owner: Caller = Caller()
    ended_at: Optional[str] = None
    cost_usd: float = 0.0
    closed_at: Optional[str] = None
    closed_by: Caller = Caller()
    closed_reason: str = ""
    effort: str = ""

    def __post_init__(self):
        if self.status not in SESSION_STATUSES:
            raise ValueError(f"session status: one of {'|'.join(SESSION_STATUSES)}, not {self.status!r}")

    @property
    def closed(self) -> bool:
        return self.closed_at is not None


@dataclass(frozen=True)
class Message:
    """Something told to a session: `pending` until a run reads it (`run` is that run), then `delivered`. `id` is the
    ledger's order (None before it is added)."""
    session: str
    at: str
    sender: str
    body: str
    state: str = "pending"
    id: Optional[int] = None
    run: str = ""
    delivered_at: Optional[str] = None

    def __post_init__(self):
        if self.state not in MESSAGE_STATES:
            raise ValueError(f"message state: one of {'|'.join(MESSAGE_STATES)}, not {self.state!r}")


@dataclass(frozen=True)
class Event:
    """One line of the trail: who declared what, which verb, on which session or run, and how it went."""
    at: str
    actor: Caller
    verb: str
    session: str = ""
    run: str = ""
    outcome: str = "ok"
    detail: str = ""


def close(entry: SessionEntry, at: str, by: Caller, reason: str = "") -> SessionEntry:
    """The session closed. Idempotent: a session already closed keeps its first closure."""
    if entry.closed:
        return entry
    return replace(entry, closed_at=at, closed_by=by, closed_reason=reason)


def rollup(runs: Sequence[Run]) -> tuple[str, Optional[str], float]:
    """(status, ended_at, cost) of a session from its runs: the status and the end are the latest run's; the cost is the sum.
    No run yet: `held`, no end, no cost."""
    if not runs:
        return "held", None, 0.0
    last = max(runs, key=lambda r: r.n)
    return last.status, last.ended_at if last.status in ENDED else None, round(sum(r.cost_usd or 0.0 for r in runs), 6)


def settled(status_alive: bool, exit_code: Optional[int], error: bool) -> str:
    """The status of a run from what was observed of its process: alive → running; gone with no exit code → lost;
    exit 0 and no error in its result → done; else failed."""
    if status_alive:
        return "running"
    if exit_code is None:
        return "lost"
    return "done" if exit_code == 0 and not error else "failed"
