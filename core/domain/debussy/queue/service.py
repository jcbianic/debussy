"""service: `Queue`, the deep module of the Queue brick: the jobs the instance's sessions and Director ask to run, in line (ADR 0050).

  list()    every job, in the order it was asked; reads the ledger alone, the console may poll it

The run, the order of service, the capacity and the cancelling are the slices that follow."""

from __future__ import annotations

from debussy.kernel.sqlite import Ledger
from debussy.queue.store import QueueStore
from debussy.queue.views import JobView


class Queue:
    def __init__(self, ledger: Ledger):
        self._store, self._lock = QueueStore(ledger), ledger.lock

    def list(self) -> list[JobView]:
        with self._lock:
            rows = self._store.jobs()
        return [JobView.model_validate({**dict(r), "owner_name": r["owner"]}) for r in rows]
