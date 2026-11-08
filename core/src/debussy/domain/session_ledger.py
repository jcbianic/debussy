"""session_ledger: the words and the pure rules of the session ledger (ADR 0012, ADR 0013).

A **session** is a Claude Code session (its uuid is the key, its `name` the handle callers use); a **run** is one execution of it
(one `claude -p`), numbered from 1. A **message** is something told to a session and not yet read by a run (ADR 0013 D5). The
ledger records them, with who asked (a `Caller`, declared, never proven) and in what context. Nothing here touches a file:
`repository.session_store` keeps the rows, the session module (`service.sessions`, `service._session_core`) writes them.

Status and closure are two things. A session's `status` is the roll-up of its runs (`held` when it has none yet: a held start
waits for its first message to be delivered). Closure is separate: `closed_at` set means the session is closed, whatever its
last run was, and its name is free again."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Optional, Sequence

from guildery.domain import limits

SESSIONS_DB = "memory/log/sessions.sqlite"

RUN_STATUSES = ("starting", "running", "done", "failed", "stopped", "lost")
SESSION_STATUSES = ("held", *RUN_STATUSES)
ENDED = ("done", "failed", "stopped", "lost")
MESSAGE_STATES = ("pending", "delivered")
KINDS = ("orchestrator", "supervisor", "worker", "builder", "other")
CALLER_KINDS = ("session", "engine", "unknown")


@dataclass(frozen=True)
class Caller:
    """Who asked, as declared: a `session` (its id and role), the `engine` (an entry: tick, spawn-drain…), or `unknown`."""
    kind: str = "unknown"
    session: str = ""
    role: str = ""
    entry: str = ""

    def __post_init__(self):
        if self.kind not in CALLER_KINDS:
            raise ValueError(f"caller kind: one of {'|'.join(CALLER_KINDS)}, not {self.kind!r}")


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
    transcript: Optional[str] = None
    resumed_from: str = ""
    exit_code: Optional[int] = None
    usage: dict = field(default_factory=dict)
    context_tokens: Optional[int] = None
    context_window: Optional[int] = None
    model_id: str = ""
    budget_exceeded: Optional[float] = None   # the cost at which the cap stopped the run
    budget_alert: Optional[float] = None      # the cost at which the alert fired (once per run)
    lost_cause: str = ""
    pid_started: Optional[float] = None       # the process's start time, to tell a reused pid from the run's own

    def __post_init__(self):
        if self.status not in RUN_STATUSES:
            raise ValueError(f"run status: one of {'|'.join(RUN_STATUSES)}, not {self.status!r}")


@dataclass(frozen=True)
class SessionEntry:
    """A session as the ledger holds it. `status`, `ended_at` and `cost_usd` are the roll-up of its runs (`rollup`); `closed_at`
    is the closure (`closed`). `tools` None means all tools. `name` is unique among the sessions not closed; '' is no name."""
    id: str
    role: str
    kind: str
    backend: str
    status: str
    started_at: str
    requester: Caller = Caller()
    cwd: str = ""
    model: str = ""
    title: str = ""
    context: str = ""
    board: str = ""
    release: str = ""
    dept: str = ""
    thread: str = ""
    items: tuple[str, ...] = ()
    ended_at: Optional[str] = None
    cost_usd: float = 0.0
    budget_usd: Optional[float] = None
    alert_usd: Optional[float] = None
    name: str = ""
    model_role: str = ""
    effort: str = ""
    tools: Optional[tuple[str, ...]] = None
    permissions: dict = field(default_factory=dict)
    worker: bool = False
    cloud_url: str = ""
    branch: str = ""
    closed_at: Optional[str] = None
    closed_by: Caller = Caller()
    closed_reason: str = ""
    closed_note: str = ""

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError(f"session kind: one of {'|'.join(KINDS)}, not {self.kind!r}")
        if self.status not in SESSION_STATUSES:
            raise ValueError(f"session status: one of {'|'.join(SESSION_STATUSES)}, not {self.status!r}")

    @property
    def closed(self) -> bool:
        return self.closed_at is not None


@dataclass(frozen=True)
class Message:
    """Something told to a session and not yet read: `pending` until a run reads it (`run` is that run), then `delivered`.
    `awaited`: the sender waits for the answer. `id` is the ledger's order (None before it is added)."""
    session: str
    at: str
    sender: str
    body: str
    awaited: bool = True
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


def kind_of(role: str, worker: bool = False) -> str:
    """What a role is, written once when its session is created."""
    if limits.is_supervisor(role):
        return "supervisor"
    if role == "build" or role.startswith("build-"):
        return "builder"
    if role.startswith("card-"):
        return "orchestrator"
    return "worker" if worker else "other"


def close(entry: SessionEntry, at: str, by: Caller, reason: str = "", note: str = "") -> SessionEntry:
    """The session closed. Idempotent: a session already closed keeps its first closure."""
    if entry.closed:
        return entry
    return replace(entry, closed_at=at, closed_by=by, closed_reason=reason, closed_note=note)


def rollup(runs: Sequence[Run]) -> tuple[str, Optional[str], float]:
    """(status, ended_at, cost) of a session from its runs: the status and the end are the latest run's; the cost is the sum.
    No run yet: `held` (a held start), no end, no cost."""
    if not runs:
        return "held", None, 0.0
    last = max(runs, key=lambda r: r.n)
    return last.status, last.ended_at if last.status in ENDED else None, round(sum(r.cost_usd or 0.0 for r in runs), 6)
