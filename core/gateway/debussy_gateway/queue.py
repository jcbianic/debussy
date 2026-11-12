"""queue: the Queue brick over HTTP. Each route calls `Queue` and returns its view.

GET  /queue/jobs     every job, in the order it was asked (cheap: the console polls it, the ledger alone)"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter

from debussy.build import Debussy
from debussy.queue import JobView


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(prefix="/queue", tags=["queue"])

    @r.get("/jobs", response_model=list[JobView])
    def list_jobs() -> list[JobView]:
        return bricks().queue.list()

    return r
