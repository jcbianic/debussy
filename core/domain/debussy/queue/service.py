"""service: `Queue`, the deep module of the Queue brick: the long commands the instance's sessions and Director ask to run, in line
(ADR 0052).

  submit(argv, cwd, caller, timeout_s)   a job, queued (refused during the pause) and the pass at once; its view
  get(id) / list()                       a job / every job: its state, its place in line and why it waits; ledger only, the console may poll
  wait(id, timeout)                      the pass, again and again, until the job ends or `timeout` seconds pass; the job's view
  output(id, offset)                     what the job wrote from `offset` on, read from its file (a verb of its own, not polled)
  cancel(id)                             a waiting job never starts; a running one has its process group stopped
  sweep()                                the engine's pass: the jobs that ended, the lost ones, those past their timeout (stopped, `expired`),
                                         then as many starts as the cap allows

A job is claimed (`running`, no pid) in one transaction, started with the ledger's lock released, then given its pid: two passes never
start the same job. A claimed job whose start never ended (the sweeper died there) is lost after `START_GRACE`. A job is marked ended
(`cancelled`, `expired`) before its group is stopped, so that nothing reads it as lost; stopping waits up to the executor's grace (5 s)
with the lock released, and a cancelled job's place is free during it: a known, bounded overlap. A group that survives SIGKILL is said
by `cancel` (SURVIVORS), and by nothing in the pass."""

from __future__ import annotations

import builtins
import shlex
import time
from collections.abc import Callable, Sequence

from debussy.kernel import caller as who
from debussy.kernel.caller import Caller
from debussy.kernel.clock import now, seconds
from debussy.kernel.errors import invalid, not_found, refused
from debussy.kernel.sqlite import Ledger
from debussy.queue import model as d
from debussy.queue.runner import Executor
from debussy.queue.store import QueueStore
from debussy.queue.views import JobView, OutputView, Swept


class Queue:
    def __init__(
        self,
        ledger: Ledger,
        executor: Executor,
        *,
        cap: int = d.CAP_DEFAULT,
        paused: Callable[[], bool] = lambda: False,
        clock: Callable[[], str] = now,
        sleep: Callable[[float], None] = time.sleep,
        poll: float = 0.5,
    ):
        self._store, self._lock, self._executor, self._cap = QueueStore(ledger), ledger.lock, executor, cap
        self._paused, self._clock, self._sleep, self._poll = paused, clock, sleep, poll

    def submit(self, argv: Sequence[str], cwd: str, caller: Caller, timeout_s: int | None = None) -> JobView:
        if not argv or not argv[0]:
            raise invalid("COMMAND", "aucune commande à lancer")
        if timeout_s is not None and timeout_s < 1:
            raise invalid("TIMEOUT", "le délai est d'au moins une seconde")
        paused = self._paused()
        with self._lock, self._store.transaction():
            verdict = d.admit(d.Facts(paused, len(self._store.running()), self._cap))
            if isinstance(verdict, d.Refused):
                raise refused(verdict.code, verdict.why)
            id = self._store.add(who.key(caller), shlex.join(argv), cwd, self._clock(), timeout_s or d.TIMEOUT_DEFAULT)
        self.sweep()
        return self.get(id)

    def get(self, id: int) -> JobView:
        with self._lock:
            job = next((j for j in self._views() if j.id == id), None)
        if job is None:
            raise not_found("JOB", f"aucun job {id}")
        return job

    def list(self) -> builtins.list[JobView]:
        with self._lock:
            return self._views()

    def wait(self, id: int, timeout: float | None = None) -> JobView:
        deadline = None if timeout is None else time.monotonic() + timeout
        while True:
            self.sweep()
            job = self.get(id)
            if job.state in d.ENDED or (deadline is not None and time.monotonic() >= deadline):
                return job
            self._sleep(self._poll)

    def output(self, id: int, offset: int = 0) -> OutputView:
        self.get(id)
        text, next_offset = self._executor.output(id, offset)
        return OutputView(text=text, offset=next_offset)

    def cancel(self, id: int) -> JobView:
        with self._lock, self._store.transaction():
            row = self._store.get(id)
            if row is None:
                raise not_found("JOB", f"aucun job {id}")
            if row["state"] not in ("queued", "running"):
                raise refused("ENDED", f"le job {id} est déjà terminé")
            self._store.end(id, "cancelled", self._clock(), None, was=row["state"])
            pid = row["pid"]
        if pid is not None and not self._executor.stop(pid):
            raise refused("SURVIVORS", f"le groupe de processus du job {id} n'a pas disparu : arrêtez-le à la main (pid {pid})")
        return self.get(id)

    def sweep(self) -> Swept:
        paused = self._paused()
        ended, lost = self._reap()
        expired = self._expire()
        return Swept(started=self._start(paused), ended=ended, lost=lost, expired=expired)

    # --------------------------------------------------------------- internal

    def _views(self) -> builtins.list[JobView]:
        """Every job as its view, the lock held: a waiting job knows its place and, from the cap, why it waits."""
        rows = self._store.jobs()
        running = sum(r["state"] == "running" for r in rows)
        verdict = d.admit(d.Facts(False, running, self._cap))
        why = verdict.why if isinstance(verdict, d.Held) else "en attente de la passe du moteur"
        waiting = [r["id"] for r in rows if r["state"] == "queued"]
        return [
            JobView.model_validate(
                {
                    **dict(r),
                    "owner_name": r["owner"],
                    "place": waiting.index(r["id"]) + 1 if r["state"] == "queued" else None,
                    "held_by": why if r["state"] == "queued" else "",
                    "lost": r["state"] == "done" and r["returncode"] is None,
                }
            )
            for r in rows
        ]

    def _reap(self) -> tuple[int, int]:
        """The running jobs that ended: read outside the lock (a process, a file), written in a transaction. A job that is gone with
        no return code is lost."""
        at = self._clock()
        with self._lock:
            rows = self._store.running()
            running = [(r["id"], r["pid"]) for r in rows if r["pid"] is not None]
            unstarted = [r["id"] for r in rows if r["pid"] is None and seconds(r["started_at"], at) >= d.START_GRACE]
        ended, lost = 0, 0
        for id in unstarted:  # claimed, and the start never ended
            with self._lock, self._store.transaction():
                self._store.end(id, "done", at, None)
            ended, lost = ended + 1, lost + 1
        for id, pid in running:
            alive = self._executor.alive(pid)
            rc = self._executor.exit_code(id)
            if alive and rc is None:
                continue
            with self._lock, self._store.transaction():
                self._store.end(id, "done", self._clock(), rc)
            ended, lost = ended + 1, lost + (rc is None)
        return ended, lost

    def _expire(self) -> int:
        """The running jobs past their timeout: marked `expired`, then their group stopped, the lock released."""
        at = self._clock()
        with self._lock:
            due = [
                (r["id"], r["pid"])
                for r in self._store.running()
                if r["pid"] is not None and seconds(r["started_at"], at) >= r["timeout_s"]
            ]
        expired = 0
        for id, pid in due:
            with self._lock, self._store.transaction():
                marked = self._store.end(id, "expired", at, None)
            if marked:
                self._executor.stop(pid)
                expired += 1
        return expired

    def _start(self, paused: bool) -> int:
        started = 0
        while True:
            with self._lock, self._store.transaction():
                if not isinstance(d.admit(d.Facts(paused, len(self._store.running()), self._cap)), d.Go):
                    return started
                row = self._store.next_queued()
                if row is None or not self._store.claim(row["id"], self._clock()):
                    return started
                id, command, cwd = row["id"], row["command"], row["cwd"]
            try:
                pid = self._executor.start(id, command, cwd)
            except OSError:
                with self._lock, self._store.transaction():
                    self._store.end(id, "done", self._clock(), 127)
            else:
                with self._lock, self._store.transaction():
                    recorded = self._store.set_pid(id, pid)
                if not recorded:  # cancelled while it started: nothing may run on
                    self._executor.stop(pid)
            started += 1
