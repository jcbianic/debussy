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
