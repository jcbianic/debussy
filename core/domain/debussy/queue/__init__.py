"""queue: the Queue brick, the line of the long commands the instance's sessions ask to run (ADR 0052): a job, its owner, its state,
its place in line. It names no other brick, and reads none (Session's runs are not its jobs): its owners are opaque keys.

Its interface is this package, and nothing else may be imported from outside the brick (the CLI, the gateway, `debussy.build`,
another brick, an extension):

    from debussy.queue import Queue
    queue.submit(["pnpm", "e2e"], cwd, caller)   # JobView: queued, or already running
    queue.get(id); queue.list()                  # JobView: its state, its place in line, why it waits, its return code
    queue.wait(id, timeout)                      # the pass until the job ends (or `timeout` seconds): its JobView
    queue.output(id, offset)                     # what it wrote from `offset` on
    queue.sweep()                                # the engine's pass: ends, lost ones, starts (Swept)

    wire(ledger, settings)  the brick on the ledger, its jobs run on this machine, their files in `<runtime>/jobs`
    SCHEMA_V1               its table, an entry of the one ledger's migrations (`debussy.schema`)

DEBUSSY_QUEUE_CAP   the most jobs running at once (default: 1, from 1 to 8)

Behind it, the brick's own files: model.py (the states, the bounds, the admission: pure), views.py (pure), store.py (its table),
service.py (`Queue`), runner.py + _supervise.py (the real executor, a supervisor per job in its own process group), fake.py (the
executor of tests). Refusals are `kernel.errors.DomainError`s. Cancelling, the timeout, the settings and the gates on the machine's
level are the slices after."""

from __future__ import annotations

from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.queue.fake import FakeExecutor
from debussy.queue.model import env_cap
from debussy.queue.runner import Local
from debussy.queue.service import Queue
from debussy.queue.store import SCHEMA_V1
from debussy.queue.views import JobView, Swept


def wire(ledger: Ledger, settings: Settings) -> Queue:
    """The brick on the ledger and on this machine; its cap is `DEBUSSY_QUEUE_CAP` (refused outside its bounds)."""
    return Queue(ledger, Local(settings.runtime / "jobs"), cap=env_cap(settings.env.get("DEBUSSY_QUEUE_CAP")), paused=settings.paused)


__all__ = ["SCHEMA_V1", "FakeExecutor", "JobView", "Queue", "Swept", "wire"]
