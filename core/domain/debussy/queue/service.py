"""service: `Queue`, the deep module of the Queue brick: the long commands the instance's sessions and Director ask to run, in line
(ADR 0052).

  submit(argv, cwd, caller, timeout_s, env, detached)   a job, queued (refused during the pause) with the terms of its owner's group copied on it, and the pass
                                         at once; its view. `env` is the caller's environment, kept by the ledger (never shown) and given back to the job whichever process starts it
  get(id) / list(history)                a job / the jobs that wait or run and the last `history` that ended (None: every one): its state, its place in line and why it waits. `list` reads the ledger alone (the console
                                         polls it) and says the capacity and what the last pass saw of the machine; `get` reads the machine now
  wait(id, timeout)                      the pass, again and again, until the job ends or `timeout` seconds pass; the job's view
  output(id, offset, limit)              a window of what the job wrote, cut on characters, read from its file (a verb of its own, not polled)
  cancel(id, caller)                     a waiting job never starts; a running one has its process group stopped. Its owner's or the Director's:
                                         another session is refused (NOT_YOURS), a guard against a mistake, never a boundary (ADR 0018)
  ceilings() / set_ceilings(req, caller) the cap, the default timeout and the holding level: the ledger's, else the environment's, else the
                                         code's; the Director sets them, anyone reads, the next decision reads them (ADR 0052)
  pause(caller) / resume(caller)         the Director holds the line (what is asked is accepted and waits, `file en pause`; what runs goes on) or lets it run
                                         again, and the pass starts what waits; idempotent, kept in the ledger, so it outlives a restart. Not `<runtime>/PAUSE`, which refuses
  held()                                 why the line is held now: the Director's pause, else the machine (what the last pass saw), empty when it holds none or nothing waits
  report(tell)                           the engine's pass after `sweep`: each detached job that ended is handed once to `tell` (its owner's word); marked told only when it says yes
  sweep()                                the engine's pass: the jobs that ended, the lost ones, those past their timeout (stopped, `expired`),
                                         then as many starts as the cap and the machine's pressure allow (read once, with the lock released)

A job is born with the memory limit in force (`mem_limit_mib`: the environment's `DEBUSSY_QUEUE_MEM`, else a quarter of the RAM; 0 none), which
its supervisor guards over the job's whole tree (ADR 0052, D9). The pass reads what the supervisor wrote, the peak and, for a tree killed past its
limit, `stopped_by` (`memory`, return code 137, the job `done`), and keeps them on the job; a cancelled or expired job keeps the peak it had.

A job is claimed (`running`, no pid) in one transaction, started with the ledger's lock released, then given its pid: two passes never
start the same job. A claimed job whose start never ended (the sweeper died there) is lost after `START_GRACE`. A job is marked ended
(`cancelled`, `expired`) before its group is stopped, so that nothing reads it as lost; stopping waits up to the executor's grace (5 s)
with the lock released, and a cancelled job's place is free during it: a known, bounded overlap. A group that survives SIGKILL is said
by `cancel` (SURVIVORS), and by nothing in the pass."""

from __future__ import annotations

import builtins
import json
import os
import shlex
import sqlite3
import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence

from debussy.kernel import caller as who
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import now, seconds
from debussy.kernel.errors import invalid, not_found, refused
from debussy.kernel.sqlite import Ledger, Settled
from debussy.queue import model as d
from debussy.queue.runner import Executor
from debussy.queue.store import QueueStore
from debussy.queue.views import JobView, OutputView, QueueCeilings, SetQueueCeilings, Swept


class Queue:
    def __init__(
        self,
        ledger: Ledger,
        executor: Executor,
        *,
        env: Mapping[str, str] | None = None,
        paused: Callable[[], bool] = lambda: False,
        pressure: Callable[[], d.Pressure] = d.Pressure,
        terms_for: Callable[[str], d.Terms] = lambda owner: d.Terms(),
        named_for: Callable[[str], d.Named] = lambda owner: d.Named(owner),
        clock: Callable[[], str] = now,
        sleep: Callable[[float], None] = time.sleep,
        poll: float = 0.5,
        ram: int | None = None,
    ):
        self._store, self._lock, self._executor, self._base = (
            QueueStore(ledger),
            ledger.lock,
            executor,
            d.baseline(env or {}, os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") if ram is None else ram),
        )
        self._paused, self._pressure, self._terms_for, self._named_for, self._clock, self._sleep, self._poll = (
            paused,
            pressure,
            terms_for,
            named_for,
            clock,
            sleep,
            poll,
        )
        self._seen = d.Pressure()  # what the last pass saw of the machine, which `list` says without reading it
        self._reported = Settled(ledger.mark)  # what `report` decides on is the ledger's alone, its refusals aside (ADR 0087, D7)

    def submit(
        self,
        argv: Sequence[str],
        cwd: str,
        caller: Caller,
        timeout_s: int | None = None,
        env: Mapping[str, str] | None = None,
        detached: bool = False,
    ) -> JobView:
        if not argv or not argv[0]:
            raise invalid("COMMAND", "aucune commande à lancer")
        if timeout_s is not None and timeout_s < 1:
            raise invalid("TIMEOUT", "le délai est d'au moins une seconde")
        paused, owner = self._paused(), who.key(caller)
        terms = self._terms_for(owner)  # what the owner's group asks, read outside the ledger's lock, kept on the job
        named = self._named_for(owner)  # who it is, read once too and kept on the job
        with self._lock, self._store.transaction():
            now_ = self._now()
            verdict = d.admit(d.Facts(paused, len(self._store.running()), now_.cap))
            if isinstance(verdict, d.Refused):
                raise refused(verdict.code, verdict.why)
            id = self._store.add(
                owner,
                shlex.join(argv),
                cwd,
                self._clock(),
                timeout_s or now_.timeout_s,
                terms.group,
                terms.share,
                json.dumps(dict(env or {})),
                now_.mem_mib,
                detached,
                named.name,
                json.dumps(named.where),
            )
        self.sweep()
        return self.get(id)

    def get(self, id: int) -> JobView:
        machine = self._pressure()  # the machine is read outside the ledger's lock
        with self._lock:
            row = self._store.get(id)
            job = self._views([row], machine)[0] if row is not None else None
        if job is None:
            raise not_found("JOB", f"aucun job {id}")
        return job

    def list(self, history: int | None = None) -> builtins.list[JobView]:
        """The jobs that wait or run, and the last `history` that ended, in the order they were asked (`history` None: every one)."""
        with self._lock:
            rows = sorted([*self._store.live(), *self._store.ended(history)], key=lambda r: int(r["id"]))
            return self._views(rows, self._seen)

    def of(self, owners: Sequence[str]) -> builtins.list[JobView]:
        """Every job these owners asked, live or ended, in the order they were asked. The ledger alone, by the owner index: no file, no
        process, for it is read in a loop."""
        if not owners:
            return []
        with self._lock:
            return self._views(self._store.of(owners), self._seen)

    def wait(self, id: int, timeout: float | None = None) -> JobView:
        deadline = None if timeout is None else time.monotonic() + timeout
        while True:
            self.sweep()
            job = self.get(id)
            if job.state in d.ENDED or (deadline is not None and time.monotonic() >= deadline):
                return job
            self._sleep(self._poll)

    def output(self, id: int, offset: int | None = 0, limit: int | None = None) -> OutputView:
        """A window of the job's output, cut on characters: from byte `offset` (None: the last `limit` bytes) by at most `limit` (None:
        to the end). Reads the file with the lock released, and neither the other jobs nor the machine."""
        with self._lock:
            if self._store.get(id) is None:
                raise not_found("JOB", f"aucun job {id}")
        data, start, size = self._executor.output(id, offset, limit)
        data, lost_head, _ = d.utf8_cut(data, start > 0, start + len(data) < size)
        start += lost_head
        return OutputView(text=data.decode(errors="replace"), offset=start + len(data), start=start, size=size)

    def held(self) -> str:
        """Why the line is held now, in words: the Director's pause (even with nothing waiting, so it is not forgotten), else the machine, from what
        the last pass saw of it; empty when it holds none or no job waits. The ledger and memory alone: the instance's page, which says it, is polled."""
        with self._lock:
            if self._queue_paused():
                return d.PAUSED_WHY
            if not self._store.queued():
                return ""
            now_ = self._now()
        verdict = d.admit(d.Facts(False, 0, now_.cap, self._seen, now_.hold_at))
        return verdict.why if isinstance(verdict, d.Held) and verdict.code == "MACHINE" else ""

    def cancel(self, id: int, caller: Caller = DIRECTOR) -> JobView:
        peak = self._executor.ending(id).peak_mib  # read outside the lock: the supervisor's file; a job that does not run has none
        with self._lock, self._store.transaction():
            row = self._store.get(id)
            if row is None:
                raise not_found("JOB", f"aucun job {id}")
            if caller.kind == "session" and who.key(caller) != row["owner"]:
                raise refused("NOT_YOURS", f"le job {id} n'est pas à cette session : seul son propriétaire, ou le Directeur, l'annule")
            if row["state"] not in ("queued", "running"):
                raise refused("ENDED", f"le job {id} est déjà terminé")
            self._store.end(id, "cancelled", self._clock(), None, was=row["state"], peak_mib=peak)
            pid = row["pid"]
        if pid is not None and not self._executor.stop(pid):
            raise refused("SURVIVORS", f"le groupe de processus du job {id} n'a pas disparu : arrêtez-le à la main (pid {pid})")
        return self.get(id)

    def ceilings(self) -> QueueCeilings:
        with self._lock:
            return self._ceilings()

    def set_ceilings(self, req: SetQueueCeilings, caller: Caller = DIRECTOR) -> QueueCeilings:
        """Set the cap, the default timeout, the holding level, the memory limit, and hand back what `reset` names. The Director's; nothing is written when
        any part of the request is refused. Lowering the cap stops no job: it holds what would start (ADR 0034, D5)."""
        d.ceilings_director_only(caller)
        sets = {
            name: value
            for name, value in (
                ("cap", None if req.cap is None else d.checked_cap(req.cap)),
                ("timeout", None if req.timeout_s is None else d.checked_timeout(req.timeout_s)),
                ("hold_at", None if req.hold_at is None else d.checked_hold_at(req.hold_at)),
                ("mem", None if req.mem_mib is None else d.checked_mem(req.mem_mib)),
            )
            if value is not None
        }
        if unknown := [name for name in req.reset if name not in d.CEILINGS]:
            raise invalid("CEILINGS", f"à rendre : {', '.join(d.CEILINGS)}, pas {', '.join(unknown)}")
        if both := sorted(set(sets) & set(req.reset)):
            raise invalid("CEILINGS", f"un plafond se règle ou se rend, pas les deux : {', '.join(both)}")
        if not (sets or req.reset):
            raise invalid("CEILINGS", "un plafond à régler : cap, timeout_s, hold_at ou mem_mib, ou à rendre avec reset")
        with self._lock, self._store.transaction():
            for name, value in sets.items():
                self._store.set_ceiling(name, value)
            for name in req.reset:
                self._store.set_ceiling(name, None)
            return self._ceilings()

    def pause(self, caller: Caller = DIRECTOR) -> QueueCeilings:
        """Hold the line, the Director's: nothing new starts, nothing running stops. Paused already, the first stamp stays."""
        d.ceilings_director_only(caller)
        with self._lock, self._store.transaction():
            self._store.pause(self._clock())
            return self._ceilings()

    def resume(self, caller: Caller = DIRECTOR) -> QueueCeilings:
        """Let the line run again, the Director's, and start at once what waits (the ledger released)."""
        d.ceilings_director_only(caller)
        with self._lock, self._store.transaction():
            self._store.resume()
            shown = self._ceilings()
        self.sweep()
        return shown

    def sweep(self) -> Swept:
        paused, machine = self._paused(), self._pressure()
        self._seen = machine
        ended, lost = self._reap()
        expired = self._expire()
        return Swept(started=self._start(paused, machine), ended=ended, lost=lost, expired=expired)

    def report(self, tell: Callable[[JobView], bool]) -> int:
        """The pass, after `sweep`: each detached job that ended (`done`, lost, `expired`; a cancelled one's owner knows) and was not told is
        handed to `tell`, which says whether it reached its owner (False: the pause, or no one to tell yet); it is marked told then only,
        so that a later pass says it again. The ledger is released while `tell` runs. How many were told; a second pass tells none. A job's
        end is written by `sweep`: while nothing was written since it last ran and was refused nothing, it reads nothing (ADR 0087, D7)."""
        if (at := self._reported.due()) is None:
            return 0
        with self._lock:
            untold = self._views(self._store.untold())
        told = 0
        for job in untold:
            if not tell(job):
                self._reported.refused()
                continue
            with self._lock, self._store.transaction():
                told += self._store.told(job.id, self._clock())
        self._reported.ran(at)
        return told

    # --------------------------------------------------------------- internal

    def _now(self) -> d.Baseline:
        """The ceilings in force: the ledger's where the Director set one, else the environment's, else the code's. Inside the lock."""
        row = self._store.ceilings()
        b = self._base
        return d.Baseline(
            cap=row["cap"] if row and row["cap"] is not None else b.cap,
            timeout_s=row["timeout_s"] if row and row["timeout_s"] is not None else b.timeout_s,
            hold_at=row["hold_at"] if row and row["hold_at"] is not None else b.hold_at,
            mem_mib=row["mem_mib"] if row and row["mem_mib"] is not None else b.mem_mib,
        )

    def _queue_paused(self) -> bool:
        row = self._store.ceilings()
        return row is not None and row["paused_at"] is not None

    def _ceilings(self) -> QueueCeilings:
        row, b = self._store.ceilings(), self._base
        said = {
            name: row is not None and row[column] is not None
            for name, column in (("cap", "cap"), ("timeout", "timeout_s"), ("hold_at", "hold_at"), ("mem", "mem_mib"))
        }
        now_ = self._now()
        source = {name: "ledger" if said[name] else b.source(name) for name in d.CEILINGS}
        return QueueCeilings.model_validate(
            {
                "cap": now_.cap, "cap_source": source["cap"], "timeout_s": now_.timeout_s, "timeout_source": source["timeout"],
                "hold_at": now_.hold_at, "hold_at_source": source["hold_at"],
                "mem_mib": now_.mem_mib, "mem_source": source["mem"],
                "paused_at": row["paused_at"] if row else None,
            }
        )  # fmt: skip

    def _views(self, rows: Sequence[sqlite3.Row], machine: d.Pressure | None = None) -> builtins.list[JobView]:
        """These jobs as their views, the lock held: a waiting job knows its place in the line and, from the cap and the `machine` it is
        given, why it waits. The line alone is read for it, never the jobs that ended."""
        line = self._store.live()
        running = [r for r in line if r["state"] == "running"]
        by_group = Counter(r["group_key"] for r in running if r["group_key"])
        now_, queue_paused = self._now(), self._queue_paused()
        waiting = {id: place for place, id in enumerate((r["id"] for r in line if r["state"] == "queued"), 1)}

        def why(r: sqlite3.Row) -> str:
            facts = d.Facts(
                False,
                len(running),
                now_.cap,
                machine or d.Pressure(),
                now_.hold_at,
                0,
                r["group_key"],
                by_group[r["group_key"]],
                r["group_share"],
                queue_paused,
            )
            verdict = d.admit(facts)
            return verdict.why if isinstance(verdict, d.Held) else "en attente de la passe du moteur"

        return [
            JobView.model_validate(
                {
                    **dict(r),
                    "owner_name": r["owner_name"] or r["owner"],
                    "owner_where": [{"key": k, "name": n} for k, n in json.loads(r["owner_where"])],
                    "place": waiting.get(r["id"]) if r["state"] == "queued" else None,
                    "held_by": why(r) if r["state"] == "queued" else "",
                    "lost": r["state"] == "done" and r["returncode"] is None,
                    "ending": d.ending(r["state"], r["returncode"], r["state"] == "done" and r["returncode"] is None, r["stopped_by"]),
                    "detached": bool(r["detached"]),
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
            ending = self._executor.ending(id)
            if alive and ending.rc is None:
                continue
            with self._lock, self._store.transaction():
                self._store.end(id, "done", self._clock(), ending.rc, peak_mib=ending.peak_mib, stopped_by=ending.stopped_by)
            ended, lost = ended + 1, lost + (ending.rc is None)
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
            peak = self._executor.ending(id).peak_mib
            with self._lock, self._store.transaction():
                marked = self._store.end(id, "expired", at, None, peak_mib=peak)
            if marked:
                self._executor.stop(pid)
                expired += 1
        return expired

    def _start(self, paused: bool, machine: d.Pressure) -> int:
        started = 0
        while True:
            with self._lock, self._store.transaction():
                now_, running, queue_paused = self._now(), self._store.running(), self._queue_paused()
                by_group = Counter(r["group_key"] for r in running if r["group_key"])
                chosen = None
                for row in self._store.queued():  # in the order they were asked; one held by its group's share lets the ones behind pass
                    verdict = d.admit(
                        d.Facts(
                            paused,
                            len(running),
                            now_.cap,
                            machine,
                            now_.hold_at,
                            started,
                            row["group_key"],
                            by_group[row["group_key"]],
                            row["group_share"],
                            queue_paused,
                        )
                    )
                    if isinstance(verdict, d.Go):
                        chosen = row
                        break
                    if not (isinstance(verdict, d.Held) and verdict.code == "GROUP"):
                        return started
                if chosen is None or not self._store.claim(chosen["id"], self._clock()):
                    return started
                id, command, cwd, env, mem = (
                    chosen["id"],
                    chosen["command"],
                    chosen["cwd"],
                    json.loads(chosen["env"]) or None,
                    chosen["mem_limit_mib"],
                )
            try:
                pid = self._executor.start(id, command, cwd, env, mem)
            except OSError:
                with self._lock, self._store.transaction():
                    self._store.end(id, "done", self._clock(), 127)
            else:
                with self._lock, self._store.transaction():
                    recorded = self._store.set_pid(id, pid)
                if not recorded:  # cancelled while it started: nothing may run on
                    self._executor.stop(pid)
            started += 1
