"""queue: the Queue brick over HTTP. Each route calls `Queue` and returns its view; the Director is the caller.

GET  /queue/jobs?history=N                the jobs that wait or run and the last N that ended (50 by default, 500 at most), in the order they were
                                          asked, each with its place in line and why it waits (cheap: the console polls it, the ledger alone)
GET  /queue/jobs/{id}                     one job, its place and, from the machine's load, why it waits (it reads the machine: not for polling); 404 JOB
GET  /queue/jobs/{id}/output?offset=N     what it wrote from byte N on, and the offset to read from next (a read of its file, the lock released:
                                          the console reads it when the job changed, not on every tick); 404 JOB
POST /queue/jobs/{id}/cancel              a waiting job never starts, a running one has its process group stopped; 404 JOB, 409 ENDED, 409 SURVIVORS
GET  /queue/ceilings                      the cap on the jobs running at once, the default timeout, the level that holds the line, each with
                                          where it comes from, and their bounds
PUT  /queue/ceilings                      {cap?, timeout_s?, hold_at?, reset?}  set them or hand them back (the next pass reads them); 422 with
                                          the mistake's code (CAP, TIMEOUT, HOLD_AT, CEILINGS), nothing changed
POST /queue/pause                         the Director holds the line: what is asked waits with its reason, what runs goes on; idempotent;
                                          the ceilings' view, `paused_at` set. Not `<runtime>/PAUSE`, which refuses
POST /queue/resume                        the line runs again and the pass starts what waits; the ceilings' view, `paused_at` null"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Query

from debussy.build import Debussy
from debussy.kernel.caller import DIRECTOR
from debussy.queue import JobView, OutputView, QueueCeilings, SetQueueCeilings


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(prefix="/queue", tags=["queue"])

    @r.get("/jobs", response_model=list[JobView])
    def list_jobs(history: int = Query(50, ge=0, le=500)) -> list[JobView]:
        return bricks().queue.list(history)

    @r.get("/jobs/{id}", response_model=JobView)
    def get_job(id: int) -> JobView:
        return bricks().queue.get(id)

    @r.get("/jobs/{id}/output", response_model=OutputView)
    def job_output(id: int, offset: int = Query(0, ge=0)) -> OutputView:
        return bricks().queue.output(id, offset)

    @r.post("/jobs/{id}/cancel", response_model=JobView)
    def cancel_job(id: int) -> JobView:
        return bricks().queue.cancel(id, DIRECTOR)

    @r.get("/ceilings", response_model=QueueCeilings)
    def queue_ceilings() -> QueueCeilings:
        return bricks().queue.ceilings()

    @r.put("/ceilings", response_model=QueueCeilings)
    def set_queue_ceilings(body: SetQueueCeilings) -> QueueCeilings:
        return bricks().queue.set_ceilings(body, DIRECTOR)

    @r.post("/pause", response_model=QueueCeilings)
    def pause_queue() -> QueueCeilings:
        return bricks().queue.pause(DIRECTOR)

    @r.post("/resume", response_model=QueueCeilings)
    def resume_queue() -> QueueCeilings:
        return bricks().queue.resume(DIRECTOR)

    return r
