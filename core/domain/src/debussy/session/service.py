"""service: `Sessions`, the deep module of the Session brick. Four verbs for callers, one pass for the engine; everything else
(the ledger, the gates, the runner, the batching of messages, the roll-up) sits behind them.

  tell(name, text, caller, start=None)   one act: start, resume, queue or hold, as the session's state asks
  get(key, steps=0)                      a session: its runs, its messages, its latest steps
  list(status=, closed=)                 the sessions, with the capacity (live runs, the cap, what waits)
  stop(key, caller, reason)              kill the live run (the session stays, resumable); a reason also closes it (its name is free again)
  sweep()                                the pass: settle runs whose process ended, deliver what waits
  annotate(key, title, caller)           change its title (only the title; never wakes it, works on a closed one)
  tree(key)                              the family of a session: its root, every sub-session below, who said what to whom

`tell` outcomes: `started` (new session), `resumed` (a new run of a session with none going), `queued` (a run is going: the message
is read by the next run, in order), `held` (a soft gate holds it: kept, the pass delivers it). A hard gate refuses (a `refused` DomainError).
Creation is explicit: `tell` on a name nothing exists for needs `start`, so a typo never starts a session.
Reads (`get`, `list`) never write: a run whose process died reads `running` until the pass settles it.
A session is addressed by name, uuid or a unique prefix of four characters or more.
Every refusal is a `kernel.errors.DomainError`: its kind (not found, invalid, refused) is what the edges translate."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import replace
from typing import Any

from debussy.kernel.caller import DIRECTOR, Caller, engine
from debussy.kernel.clock import new_id, now
from debussy.kernel.errors import invalid, not_found, refused
from debussy.session import gates, tree
from debussy.session import model as d
from debussy.session.model import Event, Message, Run, SessionEntry
from debussy.session.runner import AgentRunner, Launch, LaunchError, Ref
from debussy.session.store import SqliteSessionStore
from debussy.session.views import Capacity, Detail, Listing, MessageView, RunView, SessionView, StepView, Stopped, Swept, Tell, Told, Tree

SEPARATOR = "\n\n---\n\n"  # between the messages of one batch, read by one run


class Sessions:
    def __init__(
        self,
        store: SqliteSessionStore,
        runner: AgentRunner,
        *,
        model: str = "sonnet",
        cap: int = 4,
        paused: Callable[[], bool] = lambda: False,
        clock: Callable[[], str] = now,
        new_id: Callable[[], str] = new_id,
    ):
        self._store, self._runner = store, runner
        self._model, self._cap, self._paused, self._clock, self._new_id = model, cap, paused, clock, new_id
        self._lock = threading.RLock()

    # ------------------------------------------------------------------ writes

    def tell(self, req: Tell, caller: Caller = DIRECTOR) -> Told:
        with self._lock:
            return self._tell(req, caller)

    def stop(self, key: str, caller: Caller = DIRECTOR, reason: str = "") -> Stopped:
        """Kill the live run, if any: the session stays open and `tell` resumes it. With a `reason` the session is closed too."""
        with self._lock:
            s = self._need(key)
            live = [r for r in self._store.runs(s.id) if r.live]
            at = self._clock()
            for r in live:
                self._runner.kill(Ref(r.id, r.pid, s.id))
            with self._store.transaction():
                for r in live:
                    self._store.save_run(replace(r, status="stopped", ended_at=at))
                self._refresh(s.id)
                if reason:
                    self._store.save_session(d.close(self._need(s.id), at, caller, reason))
                self._store.log(Event(at, caller, "stop", s.id, live[0].id if live else "", detail=reason))
            return Stopped(session=s.id, name=s.name, killed=live[0].id if live else "", closed=bool(reason))

    def annotate(self, key: str, title: str, caller: Caller = DIRECTOR) -> SessionView:
        """The session's title changed (empty clears it): for the Director, its owner and the session itself. Touches no run and no
        message, wakes nothing; a closed session can be retitled."""
        with self._lock:
            s = self._need(key)
            at = self._clock()
            if not d.may_annotate(s, caller):
                with self._store.transaction():
                    self._store.log(Event(at, caller, "annotate", s.id, outcome="refused", detail="NOT_YOURS"))
                raise refused("NOT_YOURS", f"{s.name} : seuls le Directeur, son propriétaire et elle-même peuvent la retitrer")
            title = title.strip()
            if not d.valid_title(title):
                raise invalid("TITLE", f"titre invalide : une ligne, {d.TITLE_MAX} caractères au plus")
            with self._store.transaction():
                self._store.save_session(replace(s, title=title))
                self._store.log(Event(at, caller, "annotate", s.id, detail=title))
            s = self._need(s.id)
            return self._view(s, len(self._store.runs(s.id)), self._store.messages.count_pending(s.id))

    def sweep(self) -> Swept:
        """The engine's pass, idempotent: settle the live runs, then wake what waits (held starts, queued messages)."""
        with self._lock:
            settled = sum(self._settle(r) for r in self._store.runs(live=True))
            delivered = 0
            for s in self._store.messages.waiting():
                if self._wake(s, engine("sweep")) is not None:
                    delivered += 1
            return Swept(settled=settled, delivered=delivered)

    # ------------------------------------------------------------------- reads

    def get(self, key: str, *, steps: int = 0, wait_s: float | None = None) -> Detail:
        """A session. With `wait_s`, first wait that long at most for its live runs to end (settling them as it goes)."""
        if wait_s:
            deadline = time.monotonic() + wait_s
            while True:
                with self._lock:
                    live = [r for r in self._store.runs(self._need(key).id) if r.live]
                    still = [r for r in live if not self._settle(r)]
                if not still or time.monotonic() >= deadline:
                    break
                time.sleep(0.1)
        with self._lock:
            s = self._need(key)
            runs = self._store.runs(s.id)
            seen = []
            if steps and runs:
                last = runs[-1]
                seen = [StepView(kind=x.kind, text=x.text) for x in self._runner.observe(Ref(last.id, last.pid, s.id), steps).steps]
            msgs = self._store.messages.all(s.id)
            return Detail(
                session=self._view(s, len(runs), sum(m.state == "pending" for m in msgs)),
                runs=[RunView.of(r, self._who(r.requested_by.sender)) for r in runs],
                messages=[MessageView.of(m, self._who(m.sender)) for m in msgs],
                steps=seen,
            )

    def list(self, *, status: str = "", thread: str = "", closed: bool | None = False) -> Listing:
        """The sessions, newest first. By default the open ones (`closed=False`); `closed=None` for all of them."""
        with self._lock:
            if status and status not in d.SESSION_STATUSES:
                raise invalid("STATUS", f"status: one of {'|'.join(d.SESSION_STATUSES)}, not {status!r}")
            filters: dict[str, Any] = {k: v for k, v in (("status", status), ("thread", thread)) if v}
            found = self._store.sessions(closed=closed, **filters)
            views = [self._view(s, len(self._store.runs(s.id)), self._store.messages.count_pending(s.id)) for s in found]
            return Listing(
                sessions=views,
                capacity=Capacity(
                    running=self._store.count_live_runs(),
                    cap=self._cap,
                    waiting=self._store.messages.count_pending(),
                    paused=self._paused(),
                ),
            )

    def tree(self, key: str) -> Tree:
        """The family of a session: from `key` up through its owners (while an owner is a session) to the root, then the whole tree
        below it, depth first, with every message told to a session of it. A read: nothing is written."""
        with self._lock:
            s = self._need(key)
            focus = s.id
            seen = {s.id}
            while s.owner.kind == "session" and (up := self._store.by_id(s.owner.session)) is not None and up.id not in seen:
                seen.add(up.id)
                s = up
            found, runs, msgs = self._store.family(s.id, tree.MAX_SESSIONS + 1)
            partial = len(found) > tree.MAX_SESSIONS
            found = found[: tree.MAX_SESSIONS]
            ids = {x.id for x in found}
            known = self._store.names({x.owner.session for x in found} | {m.sender for m in msgs})
            names = {**known, **{x.id: x.name for x in found}}
            return Tree.of(tree.assemble(focus, s.id, found, runs, [m for m in msgs if m.session in ids], names, partial=partial))

    # ---------------------------------------------------------------- internals

    def _who(self, sender: str) -> str:
        """What to show of a sender or an owner the ledger keeps as a word or a session id: a session's name, else the word as it is."""
        return self._store.names([sender]).get(sender, sender)

    def _view(self, s: SessionEntry, runs: int, pending: int) -> SessionView:
        return SessionView.of(s, runs, pending, owner=self._who(s.owner.sender))

    def _need(self, key: str) -> SessionEntry:
        s = self._store.session(key)
        if s is None:
            raise not_found("NOT_FOUND", f"pas de session {key!r}")
        return s

    def _tell(self, req: Tell, caller: Caller) -> Told:
        at = self._clock()
        if not req.name and req.start is not None:
            req = req.model_copy(update={"name": self._free_name()})
        if not req.name:
            raise invalid("NAME", "donnez un nom (--name), ou de quoi démarrer une session (--create)")
        if req.start is not None and not d.valid_effort(req.start.effort):
            raise invalid("EFFORT", f"effort inconnu {req.start.effort!r} : {', '.join(d.EFFORTS)}")
        if not d.valid_name(req.name) and self._store.session(req.name) is None:
            raise invalid("NAME", f"nom invalide {req.name!r} : minuscules, chiffres, . _ - (64 au plus)")
        s = self._store.session(req.name)
        if s is not None and s.closed and req.fresh:
            s = None
        if s is None:
            if req.start is None:
                raise not_found("UNKNOWN", f"pas de session {req.name!r} : donnez de quoi la démarrer (--cwd, --model)")
            if (named := self._store.session(req.name)) is not None and not named.closed:
                raise invalid("EXISTS", f"{req.name!r} existe déjà")
            s = SessionEntry(
                id=self._new_id(),
                name=req.name,
                status="held",
                started_at=at,
                cwd=req.start.cwd,
                model=req.start.model or self._model,
                thread=req.start.thread,
                owner=caller,
                effort=req.start.effort,
                title=req.start.title,
                role=req.start.role,
            )
            created = True
            with self._store.transaction():
                self._store.save_session(s)
                self._store.log(Event(at, caller, "create", s.id))
        else:
            if req.start is not None:
                raise invalid("OPTIONS", "les options de démarrage ne valent qu'à la création")
            created = False
        verdict = gates.admit(gates.Ask(closed=s.closed), self._facts())
        if isinstance(verdict, gates.Refused):
            with self._store.transaction():
                self._store.log(Event(at, caller, "tell", s.id, outcome="refused", detail=verdict.code))
            raise refused(verdict.code, verdict.why)
        live = [r for r in self._store.runs(s.id) if r.live]
        with self._store.transaction():
            self._store.messages.add(Message(s.id, at, caller.sender, req.text))
            self._store.log(Event(at, caller, "tell", s.id, live[0].id if live else ""))
        if live:
            return Told(outcome="queued", session=s.id, name=s.name, run=live[0].id, n=live[0].n)
        if isinstance(verdict, gates.Held):
            return Told(outcome="held", session=s.id, name=s.name, why=verdict.why)
        run = self._wake(s, caller)
        if run is None:  # the launch failed: the message waits for the pass
            return Told(outcome="held", session=s.id, name=s.name, why="le lancement a échoué : repris par la passe")
        return Told(outcome="started" if created else "resumed", session=s.id, name=s.name, run=run.id, n=run.n)

    def _free_name(self) -> str:
        """A name for a session started without one: `session-` and the first characters of a fresh id, longer while it is taken."""
        ident = self._new_id()
        for n in range(4, len(ident) + 1):
            name = f"session-{ident[:n]}"
            taken = self._store.session(name)
            if taken is None or taken.closed:
                return name
        return f"session-{ident}"

    def _facts(self) -> gates.Facts:
        return gates.Facts(paused=self._paused(), running=self._store.count_live_runs(), cap=self._cap)

    def _wake(self, s: SessionEntry, caller: Caller) -> Run | None:
        """A new run of `s` reading everything pending in one batch, if the gates let it. The run's row and the delivery are written
        before the process is launched; a launch that fails leaves the messages pending."""
        if gates.admit(gates.Ask(closed=s.closed), self._facts()) != gates.Go():
            return None
        pending = self._store.messages.pending(s.id)
        if not pending or any(r.live for r in self._store.runs(s.id)):
            return None
        at = self._clock()
        runs = self._store.runs(s.id)
        run = Run(id=self._new_id(), session=s.id, n=len(runs) + 1, status="starting", started_at=at, requested_by=caller)
        with self._store.transaction():
            self._store.save_run(run)
            self._store.messages.deliver([m.id for m in pending if m.id is not None], run.id, at)
            self._refresh(s.id)
        launch = Launch(session=s.id, run=run.id, prompt=SEPARATOR.join(m.body for m in pending), cwd=s.cwd, model=s.model, effort=s.effort)
        try:
            ref = self._runner.launch(launch) if not runs else self._runner.send(s.id, launch)
        except LaunchError as e:
            with self._store.transaction():
                self._store.save_run(replace(run, status="failed", ended_at=self._clock(), result=e.why))
                self._store.messages.undeliver(run.id)
                self._refresh(s.id)
                self._store.log(Event(at, caller, "launch", s.id, run.id, outcome="failed", detail=e.why))
            return None
        with self._store.transaction():
            self._store.save_run(replace(run, pid=ref.pid))
        return replace(run, pid=ref.pid)

    def _settle(self, r: Run) -> int:
        """Where a live run stands, from its process; returns 1 when it ended."""
        ev = self._runner.observe(Ref(r.id, r.pid, r.session))
        status = d.settled(ev.alive, ev.exit_code, ev.summary.error)
        cost = ev.summary.cost if ev.summary.cost is not None else r.cost_usd
        with self._store.transaction():
            if status == "running":
                if r.status != "running" or cost != r.cost_usd:
                    self._store.save_run(replace(r, status="running", cost_usd=cost))
                    self._refresh(r.session)
                return 0
            self._store.save_run(
                replace(
                    r,
                    status=status,
                    ended_at=self._clock(),
                    cost_usd=cost,
                    turns=ev.summary.turns,
                    result=ev.summary.result,
                    exit_code=ev.exit_code,
                    transcript=ev.transcript,
                )
            )
            self._refresh(r.session)
            self._store.log(Event(self._clock(), engine("sweep"), "settle", r.session, r.id, outcome=status))
        return 1

    def _refresh(self, session: str) -> None:
        """The session's roll-up, from its runs (inside a transaction)."""
        s = self._need(session)
        status, ended, cost = d.rollup(self._store.runs(session))
        self._store.save_session(replace(s, status=status, ended_at=ended, cost_usd=cost))
