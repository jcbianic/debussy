"""queue: the Queue brick, the line of the long commands the instance's sessions ask to run (ADR 0052): a job, its owner, its state,
its place in line. It names no other brick, and reads none (Session's runs are not its jobs): its owners are opaque keys.

Its interface is this package, and nothing else may be imported from outside the brick (the CLI, the gateway, `debussy.build`,
another brick, an extension):

    from debussy.queue import Queue
    queue.list()            # [JobView]: every job, in the order it was asked

    wire(ledger)            the brick on the ledger
    SCHEMA_V1               its table, an entry of the one ledger's migrations (`debussy.schema`)

Behind it, the brick's own files: model.py (the states and the bounds: pure), store.py (its table), service.py (`Queue`), views.py
(what crosses the interface). Refusals are `kernel.errors.DomainError`s. The skeleton only lists; running, capacity and cancelling are
the slices after."""

from __future__ import annotations

from debussy.kernel.sqlite import Ledger
from debussy.queue.service import Queue
from debussy.queue.store import SCHEMA_V1
from debussy.queue.views import JobView


def wire(ledger: Ledger) -> Queue:
    """The brick on the ledger."""
    return Queue(ledger)


__all__ = ["SCHEMA_V1", "JobView", "Queue", "wire"]
