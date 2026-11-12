"""views: what crosses the Queue brick's interface, as pydantic models. The CLI prints them, the gateway serves them as JSON, the
console takes their shapes from the gateway's (`core/console/layers/queue/app/utils/queue.ts`)."""

from __future__ import annotations

from debussy.kernel.views import View
from debussy.queue.model import State


class JobView(View):
    """A job: the command a party asked to run, when it was asked, started and ended, how it ended. `owner` is the party's key,
    `owner_name` what a person reads: the queue names no brick, so both are the key it was given until a brick above names it."""

    id: int
    owner: str
    owner_name: str
    command: str
    cwd: str
    state: State
    requested_at: str
    started_at: str | None
    ended_at: str | None
    pid: int | None
    returncode: int | None
    timeout_s: int
    place: int | None  # a job that waits: its place in line, 1 the next to start
    held_by: str  # a job that waits: why, in words
    lost: bool  # it ended with no return code: its supervisor vanished


class OutputView(View):
    """What a job wrote from a byte `offset` on, and the offset to read from next."""

    text: str
    offset: int


class Swept(View):
    """What the pass did: jobs started, jobs that ended, of them those found lost, jobs expired (past their timeout)."""

    started: int = 0
    ended: int = 0
    lost: int = 0
    expired: int = 0
