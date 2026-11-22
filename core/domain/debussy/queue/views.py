"""views: what crosses the Queue brick's interface, as pydantic models. The CLI prints them, the gateway serves them as JSON, the
console takes their shapes from the gateway's (`core/console/layers/queue/app/utils/queue.ts`)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, StrictInt

from debussy.kernel.views import View
from debussy.queue import model as d
from debussy.queue.model import State


class JobPlace(View):
    """A place to show beside who a job is for: the opaque `key` of what it is (`agent:<id>`, `card:<n>`, `board:<id>`) and its `name`."""

    key: str
    name: str


class JobView(View):
    """A job: the command a party asked to run, when it was asked, started and ended, how it ended. `owner` is the party's key,
    `owner_name` what a person reads: the queue names no brick, so both are the key it was given until a brick above names it."""

    id: int
    owner: str
    owner_name: str
    owner_where: list[JobPlace]  # the places to show beside it, as they were named when it was deposited (the agent first)
    command: str
    cwd: str
    state: State
    requested_at: str
    started_at: str | None
    ended_at: str | None
    pid: int | None
    returncode: int | None
    timeout_s: int
    group_key: str  # the group it was born in (a board's id; empty: none) and the share of the jobs running at once that group had
    group_share: int
    place: int | None  # a job that waits: its place in line, 1 the next to start
    held_by: str  # a job that waits: why, in words
    lost: bool  # it ended with no return code: its supervisor vanished
    mem_limit_mib: int  # the memory limit it was born with (0: none), the most its tree weighed (None: never measured), and `memory` when the queue killed it for it
    peak_mib: int | None
    stopped_by: Literal["", "memory"]
    ending: d.Ending = ""  # how it ended, in one word (`model.ending`): "" while it lives
    detached: bool = False  # asked with `--detach`: its owner left to do something else, and is told when it ends


class OutputView(View):
    """A window of what a job wrote: `text` from byte `start` (more than 0: the beginning is not shown) to byte `offset`, where to read
    from next; `size` is the file's size when it was read."""

    text: str
    offset: int
    start: int = 0
    size: int = 0


class Swept(View):
    """What the pass did: jobs started, jobs that ended, of them those found lost, jobs expired (past their timeout)."""

    started: int = 0
    ended: int = 0
    lost: int = 0
    expired: int = 0


class QueueCeilings(View):
    """The instance's ceilings: the cap on the jobs running at once, the timeout a job gets when it asks for none (seconds), the level of
    the machine that holds the line, the memory a job may weigh, each with where it comes from (`ledger`: the Director set it; `env`; `default`), and the bounds they
    may be set within, so the console never copies them."""

    cap: int
    cap_source: d.Source
    cap_min: int = d.CAP_MIN
    cap_max: int = d.CAP_MAX
    timeout_s: int
    timeout_source: d.Source
    timeout_min: int = d.TIMEOUT_MIN
    timeout_max: int = d.TIMEOUT_MAX
    hold_at: str
    hold_at_source: d.Source
    mem_mib: int  # what a job queued now is born with, MiB; 0 is no limit
    mem_source: d.Source
    mem_min_mib: int = d.MEM_MIN_MIB
    mem_max_mib: int = d.MEM_MAX_MIB
    paused_at: str | None = None  # since when the Director holds the line (what is asked waits, what runs goes on); None: it runs


class SetQueueCeilings(BaseModel):
    """A ceiling set: `cap`, `timeout_s`, `hold_at`, `mem_mib`; and what is handed back to the environment's (else the code's), by name, in `reset`
    (`cap`, `timeout`, `hold_at`, `mem`). At least one thing, and no ceiling both set and handed back."""

    cap: StrictInt | None = None  # strict: `true` is not a cap of 1
    timeout_s: StrictInt | None = None
    hold_at: str | None = None
    mem_mib: StrictInt | None = None  # MiB; 0 is no limit
    reset: list[str] = []
