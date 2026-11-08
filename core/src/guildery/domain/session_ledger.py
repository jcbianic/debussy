"""session_ledger: the words and the pure rules of the session ledger (ADR 0012).

A **session** is a Claude Code session (its uuid is the key); a **run** is one execution of it (one `claude -p`), numbered from 1.
The ledger records both, with who asked for them (a `Caller`, declared, never proven) and in what context. Nothing here touches
a file: `repository.session_store` keeps the rows, `service.session_ledger` writes them."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

from guildery.domain import limits

SESSIONS_DB = "memory/log/sessions.sqlite"

RUN_STATUSES = ("starting", "running", "done", "failed", "stopped", "lost")
ENDED = ("done", "failed", "stopped", "lost")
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

    def __post_init__(self):
        if self.status not in RUN_STATUSES:
            raise ValueError(f"run status: one of {'|'.join(RUN_STATUSES)}, not {self.status!r}")


@dataclass(frozen=True)
class SessionEntry:
    """A session as the ledger holds it. `status`, `ended_at` and `cost_usd` are the roll-up of its runs (`rollup`)."""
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

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError(f"session kind: one of {'|'.join(KINDS)}, not {self.kind!r}")
        if self.status not in RUN_STATUSES:
            raise ValueError(f"session status: one of {'|'.join(RUN_STATUSES)}, not {self.status!r}")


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


def rollup(runs: Sequence[Run]) -> tuple[str, Optional[str], float]:
    """(status, ended_at, cost) of a session from its runs: the status and the end are the latest run's; the cost is the sum."""
    last = max(runs, key=lambda r: r.n)
    return last.status, last.ended_at if last.status in ENDED else None, round(sum(r.cost_usd or 0.0 for r in runs), 6)
