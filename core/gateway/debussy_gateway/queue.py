"""queue: the Queue brick over HTTP. Each route calls `Queue` and returns its view; the Director is the caller.

GET  /queue/jobs                          every job, in the order it was asked, each with its place in line and why it waits (cheap: the console
                                          polls it, the ledger alone)
GET  /queue/jobs/{id}                     one job, its place and, from the machine's load, why it waits (it reads the machine: not for polling); 404 JOB
GET  /queue/jobs/{id}/output?offset=N     what it wrote from byte N on, and the offset to read from next (a read of its file, the lock released:
                                          the console reads it when the job changed, not on every tick); 404 JOB
POST /queue/jobs/{id}/cancel              a waiting job never starts, a running one has its process group stopped; 404 JOB, 409 ENDED, 409 SURVIVORS
GET  /queue/ceilings                      the cap on the jobs running at once, the default timeout, the level that holds the line, each with
                                          where it comes from, and their bounds
PUT  /queue/ceilings                      {cap?, timeout_s?, hold_at?, reset?}  set them or hand them back (the next pass reads them); 422 with
                                          the mistake's code (CAP, TIMEOUT, HOLD_AT, CEILINGS), nothing changed"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Query

from debussy.build import Debussy
from debussy.kernel.caller import DIRECTOR
from debussy.queue import Ceilings, JobView, OutputView, SetCeilings


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(prefix="/queue", tags=["queue"])

    @r.get("/jobs", response_model=list[JobView])
    def list_jobs() -> list[JobView]:
        return bricks().queue.list()

    @r.get("/jobs/{id}", response_model=JobView)
    def get_job(id: int) -> JobView:
        return bricks().queue.get(id)

    @r.get("/jobs/{id}/output", response_model=OutputView)
    def job_output(id: int, offset: int = Query(0, ge=0)) -> OutputView:
        return bricks().queue.output(id, offset)

    @r.post("/jobs/{id}/cancel", response_model=JobView)
    def cancel_job(id: int) -> JobView:
        return bricks().queue.cancel(id, DIRECTOR)

    @r.get("/ceilings", response_model=Ceilings)
    def queue_ceilings() -> Ceilings:
        return bricks().queue.ceilings()

    @r.put("/ceilings", response_model=Ceilings)
    def set_queue_ceilings(body: SetCeilings) -> Ceilings:
        return bricks().queue.set_ceilings(body, DIRECTOR)

    return r
