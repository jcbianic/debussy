"""queue: the Queue brick, the line of the long commands the instance's sessions ask to run (ADR 0052): a job, its owner, its state,
its place in line. It names no other brick, and reads none (Session's runs are not its jobs): its owners are opaque keys.

Its interface is this package, and nothing else may be imported from outside the brick (the CLI, the gateway, `debussy.build`,
another brick, an extension):

    from debussy.queue import Queue
    queue.submit(["pnpm", "e2e"], cwd, caller, env=os.environ)   # JobView: queued, or already running; the job runs in that environment
    queue.get(id); queue.list()                  # JobView: its state, its place in line, why it waits, its return code
    queue.of(owners)                             # every job these owners asked, live or ended, in the order asked (the ledger alone)
    queue.wait(id, timeout)                      # the pass until the job ends (or `timeout` seconds): its JobView
    queue.output(id, offset)                     # what it wrote from `offset` on
    queue.cancel(id)                             # a waiting job never starts; a running one has its group stopped
    queue.ceilings(); queue.set_ceilings(req, caller)   # the cap, the default timeout, the holding level: the Director's to set
    queue.sweep()                                # the engine's pass: ends, lost ones, expired ones, starts (Swept)
    queue.report(tell)                           # the engine's, after: each detached job that ended is handed to `tell`, once (how many were told)

    inside_a_job(env)       whether a process runs under a job: what it asks to run goes in line
    duration(text)          a duration in seconds, from `90`, `90s`, `5m`, `2h`
    Pressure                how loaded the machine is (a level, what is loaded): the composition root reads it for the queue
    Named                   who an owner is (its name, the places to show): the composition root reads them at the deposit
    Terms                   what an owner's group asks (a group, its share): the composition root reads them for the queue
    wire(ledger, settings, pressure=, terms_for=, named_for=)   the brick on the ledger, its jobs run on this machine, their files in `<runtime>/jobs`
    SCHEMA_V1…V12            its tables (jobs, and the group's terms on them; the ceilings; a job's memory limit, peak and cause; the memory ceiling; the detached mark on a job; its label; the jobs by state; the pause of the line; who a job is for; the jobs by owner), entries of the one ledger's migrations (`debussy.schema`)

DEBUSSY_QUEUE_CAP       the most jobs running at once (default: 1, from 1 to 8)
DEBUSSY_QUEUE_TIMEOUT   the timeout of a job that asks for none, in seconds or `45m` (default: 30 minutes, 1 minute to 24 hours)
DEBUSSY_QUEUE_HOLD_AT   the machine's level from which the line holds, `warn` or `bad` (default: bad), or `never`: a machine the line has to itself
DEBUSSY_QUEUE_MEM       the memory a job's whole tree may weigh, `8G`, `512M` or MiB; 0 is no limit, else 64 MiB to 1 TiB (default: a quarter of the RAM).
                        The queue kills a job's tree past it. The ledger's ceilings come over these.

Behind it, the brick's own files: model.py (the states, the bounds, the admission: pure), views.py (pure), store.py (its table),
service.py (`Queue`), runner.py + _supervise.py (the real executor, a supervisor per job in its own process group), fake.py (the
executor of tests). Refusals are `kernel.errors.DomainError`s. The terms are the board's share, set in the ledger by Board (ADR 0052)."""

from __future__ import annotations

from collections.abc import Callable

from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.kernel.work import Work
from debussy.queue.fake import FakeExecutor
from debussy.queue.model import Named, Pressure, Terms, duration, inside_a_job, size
from debussy.queue.runner import Local
from debussy.queue.service import Queue
from debussy.queue.store import (
    SCHEMA_V1,
    SCHEMA_V2,
    SCHEMA_V3,
    SCHEMA_V4,
    SCHEMA_V5,
    SCHEMA_V6,
    SCHEMA_V7,
    SCHEMA_V8,
    SCHEMA_V9,
    SCHEMA_V10,
    SCHEMA_V11,
    SCHEMA_V12,
)
from debussy.queue.views import JobView, OutputView, QueueCeilings, SetQueueCeilings, Swept


def wire(
    ledger: Ledger,
    settings: Settings,
    *,
    pressure: Callable[[], Pressure] = Pressure,
    terms_for: Callable[[str], Terms] = lambda owner: Terms(),
    named_for: Callable[[str], Named] = lambda owner: Named(owner),
) -> Queue:
    """The brick on the ledger and on this machine; its variables are read from `settings.env` (refused outside their bounds). `pressure`: how
    loaded the machine is, `terms_for` what an owner's group asks and `named_for` who it is (a name, its agent, card and board), which the
    composition root reads for it (the queue names no brick): unloaded, no group and the owner's key when none is given."""
    return Queue(
        ledger,
        Local(settings.runtime / "jobs", work=Work.of(settings)),
        env=settings.env,
        paused=settings.paused,
        pressure=pressure,
        terms_for=terms_for,
        named_for=named_for,
    )


__all__ = [
    "SCHEMA_V1",
    "SCHEMA_V2",
    "SCHEMA_V3",
    "SCHEMA_V4",
    "SCHEMA_V5",
    "SCHEMA_V6",
    "SCHEMA_V7",
    "SCHEMA_V8",
    "SCHEMA_V9",
    "SCHEMA_V10",
    "SCHEMA_V11",
    "SCHEMA_V12",
    "FakeExecutor",
    "JobView",
    "Named",
    "OutputView",
    "Pressure",
    "Queue",
    "QueueCeilings",
    "SetQueueCeilings",
    "Swept",
    "Terms",
    "duration",
    "inside_a_job",
    "size",
    "wire",
]
