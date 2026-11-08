"""_session_core — what the session module's verbs, the engine's pass and the runner's reports share (ADR 0013 D5, D7, D8).
Internal: `service/sessions.py` (the four verbs) builds it; `service/session_tick.py` (`Tick.sweep`) and `service/session_runs.py`
(`SessionRuns`) are built on it next. Nothing here is agent-facing.

The ledger (`SqliteSessionStore`) is the single authority: a session row, its runs, the messages no run has read yet and the
`events` trail. Every write is one transaction with its events line; the session's status, end and cost are always the roll-up
of its runs (`session_ledger.rollup`).

Internal API (each a method of `Core`):

  reads
    resolve(key) -> SessionEntry | None   a name (the newest carrying it), a uuid, a unique 4+ prefix, or a run id
    runs(session) / latest(session) / pending(session)
    going(run) -> bool                    the run is `starting` or `running`
    facts(role="", context="") -> Facts   the world the gates read: flags, quota, limits, the pool and the queue counted in the
                                          ledger (workers running, improve-*/card-* running, held sessions, the newest start of
                                          a chantier), the machine through the Host port; role_state for `role` on `context`
    capacity() -> Capacity                session_gates.capacity(facts())
  the policy of a start
    draft(name, start, caller) -> (SessionEntry, text_prefix, text_suffix)
                                          model, effort, budget and alert by role and board, scope, release lane, kind, the
                                          improve-* cloud variant (its worktree and branch made here); SessionError 2 invalid
  writes (SessionError: 1 not found or the launch failed, 2 invalid, 3 refused, 4 busy)
    open(entry, text, sender, *, awaited, force, force_unknown) -> Told
                                          a new session: admitted, then its row, its first run and its first message in ONE
                                          transaction BEFORE the launch (held: the row with no run and its pending message;
                                          refused: nothing but an events row, then SessionError 3); a launch that fails
                                          settles the run `failed` (SessionError 1)
    queue(entry, text, sender, *, awaited) -> Told   a message for a session whose run goes: read when it ends
    deliver(session, *, message=None, force=False, queued=True) -> Told
                                          the pending messages (and `message`, written in the same transaction) read by one new
                                          run: resumed (`agent.send`) when its transcript is there, else a fresh Claude session
                                          that carries the last result; a session with no run yet starts (`agent.launch`).
                                          `Told('queued')` when nothing waits or a run goes; held when a soft gate holds it
    start_held(session) -> Told           a held start, delivered with `queued` semantics
    started(run, pid)                     the runner's report: a `starting` run is `running` with its pid
    settle(run, rc, runner_pid=0) -> Run  the run ended: cost, turns, result, usage, context and budget_exceeded read through
                                          `agent.observe` and written once (`done|failed`); then the aftermath (_aftermath), then
                                          `deliver`, then a one-shot session (session_life.ephemeral) with nothing left is closed.
                                          A run that already ended is never settled again
    lose(run) -> Run                      the process is gone with no exit code: `lost`, its cause (reboot, pid, last event,
                                          stderr); then `deliver`; a cloud session that may live on: the governor gets its URL
    check(run) -> Run                     a going run looked at: alive, its transcript learnt and its budget alert fired once;
                                          dead, settled (an exit code) or lost
    stop_run(run, note="") -> Run         `agent.kill`, then `stopped` (a run that already ended is left as it is)
    close(session, reason, note="", by=None) -> SessionEntry   the closure (idempotent); the name is free again
    refused(verb, session, cause, reason) an events row for a refusal
    notice(entry, why) -> str             a cloud session whose run ended or stopped may still work: the governor and `warn`
                                          get the URL to archive ("" for a local or closed one)
"""
from __future__ import annotations

import re
import sqlite3
import uuid
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Callable, Mapping, Optional, Sequence

from guildery.domain import limits, role_settings
from debussy.domain import session_gates, session_life
from debussy.domain import session_ledger as d
from guildery.domain.policy import Policy
from debussy.domain.session_gates import Ask, Capacity, Facts, Held, Machine, Refused
from debussy.domain.session_ledger import Caller, Event, Message, Run, SessionEntry
from debussy.repository.agent_runner import AgentRunner, CloudError, Launch, Ref
from guildery.repository.git import GitError
from guildery.repository.host import Host
from debussy.repository.session_store import SqliteSessionStore
from guildery.repository.settings import Settings
from guildery.repository.state_store import PARIS, StateStore
from debussy.service._aftermath import Aftermath, Places, is_build, num_text
from debussy.service.agent_ops import EFFORTS, Start
from guildery.service.switches import Switches

RESULT_MAX = 2000
GOING = ("starting", "running")
CLOUD = "claude-cloud"
DRAIN = "drain"            # the closure note of a session closed with drain=True: its accepted messages are still read
_ITEM = re.compile(r"(pr|issue)-[0-9]+")
_TICK_SUFFIX = re.compile(r"-\d{8}-\d{6}$")
_CONTEXT_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,40}")
_POOLED = ("improve-", "card-")
_CLOUD_URL = "https://claude.ai/code/"


class SessionError(Exception):
    """What stopped a verb. `code` is the CLI's exit code: 1 not found or the run did not start, 2 invalid, 3 refused (the
    caller waits and does not retry), 4 busy (a run of that session goes); `cause` the gate's cause (PAUSE, POOL, CLOSED…)."""

    def __init__(self, reason: str, code: int = 1, cause: str = ""):
        super().__init__(reason)
        self.reason, self.code, self.cause = reason, code, cause


@dataclass(frozen=True)
class Told:
    """What `tell` did: `started` (a new session's first run), `resumed` (a new run of an existing session), `queued` (a run
    goes: the message waits for its end), `held` (a soft gate holds it: the message waits for the engine's pass). `session` the
    session's uuid, `run` the run started (or the one going, when queued), `n` its number; `cause`/`reason`: why it is held."""
    outcome: str
    session: str
    run: str = ""
    n: int = 0
    cause: str = ""
    reason: str = ""


class _Refusal(Exception):
    def __init__(self, verdict: Refused):
        super().__init__(verdict.reason)
        self.verdict = verdict


class Core:
    """`ledger`: the SQLite ledger; `state`: the state files (mail, events log); `local`/`cloud`: the AgentRunner adapters (a
    session's `backend` picks one); `spend`: what reads the quota (`quota()`, service.ledger.Ledger); `caller`: who writes
    (requested_by, closed_by, the events' actor)."""

    def __init__(self, ledger: SqliteSessionStore, state: StateStore, settings: Settings, places: Places, *,
                 local: AgentRunner, cloud: Optional[AgentRunner], spend, caller: Caller, clock: Callable[[], datetime],
                 sleep: Callable[[float], None], host: Optional[Host], github, git: Callable, shell: Callable,
                 policy: Optional[Policy], warn: Callable[[str], None]):
        self._db, self._state, self._settings, self._at = ledger, state, settings, places
        self._local, self._cloud, self._spend, self._caller = local, cloud, spend, caller
        self._clock, self._host, self._git, self._policy, self._warn = clock, host, git, policy, warn
        self._template_cache: Optional[role_settings.Template] = None
        self._after = Aftermath(state, settings, places, clock=clock, sleep=sleep, shell=shell, github=github, git=git,
                                capacity=self.capacity, busy=self._busy, warn=warn)

    # ================================================================== reads

    def resolve(self, key: str) -> Optional[SessionEntry]:
        if not key:
            return None
        live = self._db.sessions(name=key, closed=False, limit=1)
        entry = live[0] if live else self._db.session(key)
        if entry is None:
            found = self._db.runs(id=key)
            entry = self._db.session(found[0].session) if found else None
        return entry

    def runs(self, session: str) -> list[Run]:
        return self._db.runs(session)

    def latest(self, session: str) -> Optional[Run]:
        runs = self._db.runs(session)
        return runs[-1] if runs else None

    def pending(self, session: str) -> list[Message]:
        return self._db.messages.pending(session)

    def messages(self, session: str) -> list[Message]:
        return self._db.messages.all(session)

    @staticmethod
    def one_shot(entry: SessionEntry) -> bool:
        """Whether the session is closed when its run ends: by its name (`session_life.ephemeral`), except a session the Director
        created from the console, which he may always come back to."""
        by = entry.requester
        if by.kind == "engine" and by.entry == "console":
            return False
        return session_life.ephemeral(entry.name or entry.role)

    def run(self, run_id: str) -> Run:
        found = self._db.runs(id=run_id)
        if not found:
            raise SessionError(f"no such run: {run_id}", 1)
        return found[0]

    @staticmethod
    def going(run: Optional[Run]) -> bool:
        return run is not None and run.status in GOING

    def observe(self, entry: SessionEntry, run: Run, steps: int = 0):
        return self._agent(entry).observe(self._ref(entry, run), steps)

    def facts(self, role: str = "", context: str = "") -> Facts:
        s = self._settings
        going = [e for st in GOING for e in self._db.sessions(status=st)]
        last = None
        for e in self._db.sessions(limit=200):
            if e.worker:
                runs = self._db.runs(e.id)
                when = _instant(runs[-1].started_at) if runs else None
                if when is not None and (last is None or when > last):
                    last = when
        return Facts(snapshot=self._snapshot(), role_state=self._role_state(role, context) if role else "",
                     release_off=self._release_off(), workers=sum(1 for e in going if e.worker),
                     improve_running=sum(1 for e in going if e.role.startswith(_POOLED)),
                     pool_max=int(s.number("POOL_MAX", 0)), improve_max=int(s.number("IMPROVE_MAX", 0)),
                     waiting=len(self._db.messages.held()), spawn_gap=s.get("SPAWN_GAP_S"), last_worker_start=last,
                     machine=self._machine())

    def capacity(self) -> Capacity:
        return session_gates.capacity(self.facts())

    # ================================================================== the policy of a start

    def draft(self, name: str, start: Start, caller: Caller) -> "tuple[SessionEntry, str, str]":
        """The session `start` opens under `name` (not written): (entry, text_prefix, text_suffix). The role's model, effort
        and budget come from the template (core/etc/model-policy.json, guildery.conf's BUILD_* and SESSION_BUDGET_USD), the
        board's `roles` block over it, an explicit option over both; a builder takes BUILD_ALERT_USD and its cap; a cloud run
        has no cap, alert or effort. A new improve-* with no cwd goes to the cloud when asked or when operating/workers.json
        says `improve_where: cloud`: its worktree and branch are made here, the cloud section appended to its text."""
        role = start.role
        if not role or role.startswith("-"):
            raise SessionError("refusing to start: role must not start with '-'", 2)
        cwd, cloud, suffix = start.cwd, start.cloud, ""
        if role.startswith("improve-") and not cwd and (cloud or self._improve_where() == "cloud"):
            cwd, suffix, cloud = self._improve_prepare(role), _improve_tail(role), True
        template = self._template()
        setting = template.for_role(role)
        board = self._board(role, start.context)
        over = {n: f.value for n, f in (("model", board.model), ("effort", board.effort), ("budget", board.budget))
                if f.state == "over"} if board else {}
        policy_model = "" if setting.model == template.for_role("").model else setting.model.value
        model_role = start.model or over.get("model") or policy_model or "default"
        effort = start.effort or over.get("effort") or setting.effort.value or ""
        if effort and effort not in EFFORTS:
            raise SessionError(f"unknown effort in model-policy.json for {role}: {effort}", 2)
        budget, alert = start.budget, start.alert_usd
        if is_build(role):
            alert = setting.alert.value if setting.alert else None
            if budget is None:
                budget = over.get("budget", setting.budget.value)
        elif alert is None and budget is None:
            budget = over.get("budget", template.for_role("").budget.value)
        if cloud:
            budget, alert, effort = None, None, ""
        model_id = self._settings.get(f"MODEL_{model_role}")
        if not model_id:
            raise SessionError(f"unknown model role: {model_role}", 2)
        items, release, dept = self._scope(start)
        worker = limits.is_worker(role, start.thread, self._departments())
        branch = ""
        if cloud:
            branch = self._branch(cwd)
            live = next((e for e in self._db.sessions(backend=CLOUD, closed=False) if branch and e.branch == branch), None)
            if live is not None:
                raise SessionError(f"refusing to start {branch} in the cloud again: the cloud session {live.name or live.id[:8]} may still "
                                   f"live and write it ({live.cloud_url}). Tell it to go on; or archive it on claude.ai/code, then "
                                   f"debussy session stop {live.name or live.id[:8]} --reason archived", 4)
        entry = SessionEntry(
            id=str(uuid.uuid4()), name=name, role=role, kind=d.kind_of(role, worker), backend=CLOUD if cloud else "claude",
            status="held", started_at=self._now(), requester=caller, cwd=cwd or str(self._at.home),
            model="cloud" if cloud else model_id, model_role=model_role, effort=effort, title="", context=start.context,
            board=start.board, release=release, dept=dept, thread=start.thread, items=items, budget_usd=budget, alert_usd=alert,
            tools=None if start.tools is None else tuple(t.strip() for t in start.tools.split(",") if t.strip()),
            permissions=dict(start.permissions or {}), worker=worker, branch=branch)
        return entry, "", suffix

    # ================================================================== writes

    def open(self, entry: SessionEntry, text: str, sender: str, *, awaited: bool = True, force: bool = False,
             force_unknown: bool = False, supersede: str = "") -> Told:
        """A new session (see the module's docstring). `supersede`: an idle session closed `superseded` in the same transaction
        (a fresh start under its name; a refusal leaves it open)."""
        entry = replace(entry, title=_title(text))
        ask = self._ask(entry, force=force, force_unknown=force_unknown, queued=False)
        state = self._role_state(entry.role, entry.context)
        message = Message(entry.id, self._now(), sender, text, awaited)
        refused: Optional[Refused] = None
        run = None
        try:
            run = self._create(entry, message, ask, state, supersede)
        except _Refusal as r:
            refused = r.verdict
        if isinstance(run, Told):
            return run
        if refused is not None:
            self.refused("tell", "", refused.cause, refused.reason, name=entry.name)
            raise SessionError(f"refusing to spawn {entry.role}: {refused.reason}; wait for it, don't retry", 3, refused.cause)
        self._launch(entry, run, text, None, first=True)
        return Told("started", entry.id, run.id, run.n)

    def _create(self, entry: SessionEntry, message: Message, ask: Ask, state: str, supersede: str):
        """The transaction of a new session: the run opened, or Told('held'); _Refusal rolls everything back (the superseded
        session stays open)."""
        with self._db.transaction():
            old = self._db.session(supersede) if supersede else None
            if old is not None and not old.closed:
                if self.going(self.latest(old.id)):
                    raise SessionError(f"session {old.name or old.id[:8]} is running: tell it, or stop it first", 4)
                self._db.save_session(d.close(old, self._now(), self._caller, "superseded"))
                self._event("session.close", old.id, outcome="superseded")
            if (taken := self._db.session(entry.name)) is not None and entry.name and not taken.closed:
                raise SessionError(f"a session named {entry.name} exists ({taken.id[:8]}): tell it", 4)
            verdict = session_gates.admit(ask, replace(self.facts(), role_state=state))
            if isinstance(verdict, Refused):
                raise _Refusal(verdict)
            try:
                self._db.save_session(entry)
            except sqlite3.IntegrityError as e:   # another writer took the name between the check and now
                raise SessionError(f"a session named {entry.name} was just started: tell it", 4) from e
            self._event("session.create", entry.id)
            kept = self._db.messages.add(message)
            if isinstance(verdict, Held):
                self._event("session.hold", entry.id, outcome=verdict.cause, detail=verdict.reason)
                return Told("held", entry.id, cause=verdict.cause, reason=verdict.reason)
            return self._open_run(entry, [], [kept])

    def queue(self, entry: SessionEntry, text: str, sender: str, *, awaited: bool = True) -> Told:
        with self._db.transaction():
            latest = self.latest(entry.id)
            self._db.messages.add(Message(entry.id, self._now(), sender, text, awaited))
            self._event("message.queue", entry.id, latest.id if latest else "")
        return Told("queued", entry.id, latest.id if latest else "", latest.n if latest else 0)

    def deliver(self, session: str, *, message: Optional[Message] = None, force: bool = False, queued: bool = True,
                draining: bool = False, force_unknown: bool = False) -> Told:
        """See the module's docstring. A closed session takes nothing, unless it was closed with drain (its accepted messages
        are read: `draining`, or its closure note)."""
        entry = self._db.session(session)
        if entry is None:
            raise SessionError(f"no such session: {session}", 1)
        if message is None and not self._db.messages.count_pending(entry.id):
            return Told("queued", entry.id)   # nothing waits: nothing to admit, nothing to refuse
        try:
            state = self._role_state(entry.role, entry.context)
        except SessionError as e:
            return Told("held", entry.id, cause="CONTEXT", reason=e.reason)
        drain = draining or (entry.closed and entry.closed_note == DRAIN)
        refused: Optional[Refused] = None
        with self._db.transaction():
            runs = self._db.runs(entry.id)
            if self.going(runs[-1] if runs else None):
                if message is not None:
                    self._db.messages.add(message)
                    self._event("message.queue", entry.id, runs[-1].id)
                return Told("queued", entry.id, runs[-1].id, runs[-1].n)
            awaited = force or any(m.awaited for m in self._db.messages.pending(entry.id)) or bool(message and message.awaited)
            ask = replace(self._ask(entry, force=awaited and not queued, force_unknown=force_unknown and not queued, queued=queued),
                          closed=entry.closed and not drain)
            verdict = session_gates.admit(ask, replace(self.facts(), role_state=state))
            if isinstance(verdict, Refused):
                refused = verdict
            else:
                if message is not None:
                    self._db.messages.add(message)
                pending = self._db.messages.pending(entry.id)
                if not pending:
                    return Told("queued", entry.id)
                if isinstance(verdict, Held):
                    self._event("run.hold", entry.id, outcome=verdict.cause, detail=verdict.reason)
                    return Told("held", entry.id, cause=verdict.cause, reason=verdict.reason)
                run = self._open_run(entry, runs, pending)
        if refused is not None:
            self.refused("deliver", entry.id, refused.cause, refused.reason)
            if message is not None:
                raise SessionError(f"refusing to wake {entry.name or entry.id[:8]}: {refused.reason}; don't retry", 3, refused.cause)
            return Told("held", entry.id, cause=refused.cause, reason=refused.reason)
        prior = runs[-1] if runs else None
        text = self._batch(pending, first=prior is None)
        self._launch(entry, run, text, prior, first=prior is None, redeliver=pending if prior is not None else ())
        return Told("started" if prior is None else "resumed", entry.id, run.id, run.n)

    def start_held(self, session: str) -> Told:
        return self.deliver(session, queued=True)

    def started(self, run_id: str, pid: int) -> Run:
        with self._db.transaction():
            run = self.run(run_id)
            if run.status != "starting":
                return run
            run = replace(run, status="running", pid=pid or run.pid)
            self._save_run(run)
            self._event("run.start", run.session, run.id)
        return run

    def settle(self, run_id: str, rc: int, runner_pid: int = 0) -> Run:
        run = self.run(run_id)
        if not self.going(run):
            return run
        entry = self._entry(run.session)
        ev = self.observe(entry, run)
        s = ev.summary
        exceeded = s.cost if s.capped else run.budget_exceeded
        head = (f"Stopped: budget cap reached (${num_text(round(exceeded * 100) / 100)} of ${num_text(entry.budget_usd)}). "
                if exceeded is not None else "")
        status = "failed" if (s.error or exceeded is not None or rc != 0) else "done"
        with self._db.transaction():
            run = self.run(run_id)
            if not self.going(run):
                return run
            run = replace(run, status=status, ended_at=self._now(), exit_code=rc, cost_usd=s.cost, turns=s.turns,
                          budget_exceeded=exceeded, result=(head + (s.result or ""))[:RESULT_MAX],
                          transcript=run.transcript or ev.transcript, usage=s.usage or run.usage,
                          context_tokens=ev.context.tokens if ev.context else run.context_tokens,
                          context_window=ev.context.window if ev.context else run.context_window,
                          model_id=(ev.context.model if ev.context and ev.context.model else run.model_id or entry.model),
                          pid=run.pid or runner_pid or None)
            entry = self._save_run(run)
            self._event("run.settle", run.session, run.id, outcome=status)
        self._after.ended(entry, run, self.runs(entry.id))
        self._follow(entry)
        return run

    def lose(self, run_id: str) -> Run:
        run = self.run(run_id)
        if not self.going(run):
            return run
        entry = self._entry(run.session)
        cause = self._lost_cause(entry, run)
        with self._db.transaction():
            run = self.run(run_id)
            if not self.going(run):
                return run
            run = replace(run, status="lost", ended_at=self._now(), lost_cause=cause)
            entry = self._save_run(run)
            self._event("run.settle", run.session, run.id, outcome="lost", detail=cause)
        self.notice(entry, "son veilleur a disparu (lost)")
        self._follow(entry)
        return run

    def check(self, run_id: str) -> Run:
        run = self.run(run_id)
        if not self.going(run):
            return run
        entry = self._entry(run.session)
        ev = self.observe(entry, run)
        if not ev.alive:
            return self.settle(run_id, ev.exit_code) if ev.exit_code is not None else self.lose(run_id)
        fire = entry.alert_usd is not None and limits.budget_alert(ev.summary.cost_est, entry.alert_usd, run.budget_alert is not None)
        learn = not run.transcript and ev.transcript
        if not (fire or learn):
            return run
        with self._db.transaction():
            run = self.run(run_id)
            if not self.going(run):
                return run
            fire = fire and run.budget_alert is None
            run = replace(run, transcript=run.transcript or ev.transcript,
                          budget_alert=ev.summary.cost_est if fire else run.budget_alert)
            self._save_run(run)
        if fire:
            self._after.alert(entry, run, ev.summary.cost_est)
        return run

    def stop_run(self, run_id: str, note: str = "") -> Run:
        run = self.run(run_id)
        if not self.going(run):
            return run
        entry = self._entry(run.session)
        self._agent(entry).kill(self._ref(entry, run))
        with self._db.transaction():
            run = self.run(run_id)
            if not self.going(run):
                return run
            run = replace(run, status="stopped", ended_at=self._now(), result=note or run.result)
            self._save_run(run)
            self._event("run.stop", run.session, run.id, outcome="stopped", detail=note)
        return run

    def close(self, session: str, reason: str, note: str = "", by: Optional[Caller] = None) -> SessionEntry:
        with self._db.transaction():
            entry = self._entry(session)
            if entry.closed:
                return entry
            entry = d.close(entry, self._now(), by or self._caller, reason, note)
            self._db.save_session(entry)
            self._event("session.close", entry.id, outcome=reason, detail=note)
        return entry

    def refused(self, verb: str, session: str, cause: str, reason: str, *, name: str = "") -> None:
        self._db.log(Event(self._now(), self._caller, f"{verb}.refused", session, "", cause or "refused",
                           (f"{name}: " if name else "") + reason))

    def notice(self, entry: SessionEntry, why: str) -> str:
        if entry.backend != CLOUD or entry.closed:
            return ""
        who, url, branch = entry.name or entry.id[:8], entry.cloud_url or "(URL inconnue)", entry.branch or "?"
        text = (f"La session cloud de {entry.role} ({who}) reste ouverte : son exécution est finie ({why}), pas la session, "
                f"qui peut encore pousser sa branche {branch} et écrire sur GitHub. Seul l'archivage la coupe : à archiver sur "
                f"claude.ai/code, {url}. Une fois archivée : `debussy session stop {who} --reason archived`. D'ici là, sa branche "
                f"n'est pas relancée (`debussy session tell {who} -- …` pour continuer avec elle).")
        self._state.post(self._at.mail / "governor", "cloud",
                         text + "\nDis-le au Director maintenant (pas de reply_to) : le lien à archiver est ci-dessus.",
                         f"cloud-open-{entry.id[:8]}", headers={"at": self._now()})
        self._warn(text)
        return text

    # ================================================================== internal: runs

    def _open_run(self, entry: SessionEntry, runs: Sequence[Run], pending: Sequence[Message]) -> Run:
        """Run n+1, `starting`, the messages it reads delivered to it, the session rolled up: inside the caller's transaction."""
        prior = runs[-1] if runs else None
        run = Run(str(uuid.uuid4()), entry.id, len(runs) + 1, "starting", self._now(), self._caller,
                  resumed_from=prior.id if prior else "")
        self._db.save_run(run)
        self._db.messages.deliver([m.id for m in pending if m.id is not None], run.id, self._now())
        self._db.save_session(_rolled(entry, [*runs, run]))
        self._event("run.open", entry.id, run.id)
        return run

    def _launch(self, entry: SessionEntry, run: Run, text: str, prior: Optional[Run], *, first: bool,
                redeliver: Sequence[Message] = ()) -> None:
        """The process started (after the transaction): `running` with its pid; a launch that fails settles the run `failed`
        (the messages of a later run go back in line) and raises SessionError 1."""
        agent = self._agent(entry)
        resume = None
        if prior is not None:
            if entry.backend == CLOUD:
                resume = session_life.Resume(entry.cloud_url.removeprefix(_CLOUD_URL), "")
            else:
                found = agent.observe(self._ref(entry, prior)).transcript
                plan = session_life.resume_or_fresh(session_life.Prior(prior.id, entry.id, entry.role, "claude", prior.result), found)
                resume = plan if isinstance(plan, session_life.Resume) else None
                if isinstance(plan, session_life.Fresh):
                    text = plan.carry + text
        prompt = self._at.logs / f"{run.id}.prompt.md"
        self._at.logs.mkdir(parents=True, exist_ok=True)
        self._state.write(prompt, text.rstrip("\n") + "\n")
        launch = Launch(entry.id, run.id, prompt, entry.cwd, entry.model, str(self._at.home), entry.effort, entry.budget_usd,
                        None if entry.tools is None else ",".join(entry.tools), entry.permissions or None)
        try:
            ref = agent.send(resume.session, launch) if resume is not None else agent.launch(launch)
        except (CloudError, OSError, RuntimeError, ValueError) as e:
            why = getattr(e, "why", "") or str(e)
            with self._db.transaction():
                failed = replace(self.run(run.id), status="failed", ended_at=self._now(), result=f"launch failed: {why}"[:400])
                self._save_run(failed)
                for m in redeliver:
                    self._db.messages.add(Message(m.session, m.at, m.sender, m.body, m.awaited))
                self._event("run.settle", entry.id, run.id, outcome="failed", detail=f"launch failed: {why}"[:400])
            raise SessionError(f"spawn of {entry.role} failed: {why}", 1) from e
        with self._db.transaction():
            cur = self.run(run.id)
            if entry.backend == CLOUD and ref.session:
                fresh = self._entry(entry.id)
                self._db.save_session(replace(fresh, cloud_url=_CLOUD_URL + ref.session, branch=fresh.branch or self._branch(entry.cwd)))
            if cur.status == "starting":
                self._save_run(replace(cur, status="running", pid=ref.pid))
                self._event("run.start", entry.id, run.id)

    def _follow(self, entry: SessionEntry) -> None:
        """After a run's end: what waits is delivered; a one-shot session with nothing left is closed."""
        try:
            self.deliver(entry.id)
        except SessionError:
            pass   # the messages stay
        entry = self._entry(entry.id)
        if entry.closed or not self.one_shot(entry):
            return
        if self.going(self.latest(entry.id)) or self._db.messages.count_pending(entry.id):
            return
        self.close(entry.id, "one-shot")

    def _save_run(self, run: Run) -> SessionEntry:
        """The run written, its session rolled up: inside the caller's transaction."""
        self._db.save_run(run)
        entry = _rolled(self._entry(run.session), self._db.runs(run.session))
        self._db.save_session(entry)
        return entry

    def _batch(self, pending: Sequence[Message], *, first: bool) -> str:
        """The text a run reads: a first run its first message as written (the rest after it as a batch), a later one the batch."""
        msgs = [session_life.Message(m.sender, m.at, m.body) for m in pending]
        if first:
            return msgs[0].body + ("\n\n" + session_life.batch_prompt(msgs[1:]) if len(msgs) > 1 else "")
        return session_life.batch_prompt(msgs)

    def _agent(self, entry: SessionEntry) -> AgentRunner:
        if entry.backend == CLOUD:
            if self._cloud is None:
                raise SessionError("no cloud runner here", 1)
            return self._cloud
        return self._local

    @staticmethod
    def _ref(entry: SessionEntry, run: Run) -> Ref:
        session = entry.cloud_url.removeprefix(_CLOUD_URL) if entry.backend == CLOUD and entry.cloud_url else entry.id
        return Ref(run.id, run.pid, session, run.transcript)

    def _entry(self, session: str) -> SessionEntry:
        entry = self._db.session(session)
        if entry is None:
            raise SessionError(f"no such session: {session}", 1)
        return entry

    def _busy(self, pr: int, worktree: str) -> str:
        found = [e for st in GOING for e in self._db.sessions(status=st)
                 if e.role == f"review-{pr}" or (e.cwd or "").rstrip("/") == worktree]
        return ", ".join(f"{e.role} {e.id[:8]}" for e in found)

    def _event(self, verb: str, session: str = "", run: str = "", outcome: str = "ok", detail: str = "") -> None:
        self._db.log(Event(self._now(), self._caller, verb, session, run, outcome, detail))

    def _now(self) -> str:
        return self._clock().isoformat(timespec="seconds")

    def _ask(self, entry: SessionEntry, *, force: bool = False, force_unknown: bool = False, queued: bool = False) -> Ask:
        return Ask(role=entry.role, name=entry.name, thread=entry.thread, force=force, force_unknown=force_unknown,
                   cloud=entry.backend == CLOUD, queued=queued, board=limits.board_of(entry.board), context=entry.context,
                   release=entry.release, closed=entry.closed)

    def _lost_cause(self, entry: SessionEntry, run: Run) -> str:
        """Why a run vanished without finishing: facts only (the host rebooted after its start, its runner's pid, the last
        event it wrote and when, the tail of its stderr)."""
        parts = []
        started = _instant(run.started_at) or 0
        boot = self._host.boot_time() if self._host is not None else None
        if boot is not None and boot.timestamp() > started:
            parts.append(f"host rebooted at {boot.strftime('%Y-%m-%d %H:%M:%S')} after the start")
        elif not run.pid:
            parts.append("no runner pid recorded: the launch died before starting it")
        else:
            parts.append(f"runner pid {run.pid} gone without its end (killed: service restart, kill, OOM?)")
        out, err = self._at.logs / f"{run.id}.jsonl", self._at.logs / f"{run.id}.err"
        try:
            size, mtime = out.stat().st_size, out.stat().st_mtime
        except OSError:
            size, mtime = 0, 0
        if size:
            last = self.observe(entry, run).last_event
            at = datetime.fromtimestamp(mtime).astimezone().isoformat(timespec="seconds")
            parts.append(f"last {entry.backend} event {last or 'unreadable'} at {at}")
        else:
            parts.append(f"the run wrote no event ({out.name} empty or missing)")
        try:
            tail = " ".join(err.read_text(errors="replace").splitlines()[-2:])[:200]
        except OSError:
            tail = ""
        if tail.strip():
            parts.append(f"stderr: {tail}")
        return "; ".join(parts)

    # ================================================================== internal: the world the gates read

    def _snapshot(self) -> limits.Snapshot:
        s = self._settings
        flags = Switches(self._at.home, s, self._at.runtime).flags()
        reading = None
        if self._spend is not None:
            q = self._spend.quota()
            if q.week is not None and q.fetched_at is not None:
                reading = limits.Quota(q.week.percent, q.week.resets_at.timestamp(), q.fetched_at.timestamp(),
                                       q.five_hour.percent if q.five_hour else None)
        lim = limits.Limits(weekly_hard_pct=s.number("WEEKLY_HARD_PCT", 95), five_hour_hold_pct=s.number("FIVE_HOUR_HOLD_PCT", 90),
                            five_hour_frugal_pct=s.number("FIVE_HOUR_FRUGAL_PCT", 40), pace_until=_instant(s.get("PACE_UNTIL")))
        budget = limits.Budget(week=self._level("BUDGET_WEEK"), five_hour=self._level("BUDGET_5H"))
        return limits.Snapshot(now=self._clock().timestamp(), flags=flags, quota=reading, limits=lim, budget=budget,
                               pause_allow=tuple(s.words("PAUSE_ALLOW")), quota_unknown_allow=tuple(s.words("QUOTA_UNKNOWN_ALLOW")),
                               departments=self._departments())

    def _level(self, prefix: str) -> Optional[limits.Level]:
        until = _instant(self._settings.get(prefix + "_UNTIL"))
        mode = self._settings.get(prefix)
        if not mode or until is None:
            return None
        cap = self._settings.get(prefix + "_CAP").strip()
        return limits.Level(mode, until, float(cap) if cap.isdigit() else None)

    def _release_off(self) -> dict:
        folder = self._at.home / "operating/RELEASE_OFF"
        if not folder.is_dir():
            return {}
        return {f.name: _first_line(f.read_text(errors="replace")) for f in folder.iterdir() if f.is_file()}

    def _machine(self) -> Optional[Machine]:
        if self._host is None:
            return None
        s = self._settings
        try:
            q: Optional[int] = len([p for p in (self._at.runtime / "verify/queue").iterdir() if p.is_file() and p.suffix == ".json"])
        except FileNotFoundError:
            q = 0   # no verify queue was ever created: nothing waits; an unreadable one stays unknown (fail safe)
        except OSError:
            q = None
        ld = self._host.load()
        return Machine(load1=ld.load1, cores=ld.cores, psi=ld.psi, cpu_wait=ld.cpu_wait, verify_queue=q,
                       verify_off=(self._at.home / "operating/NO_VERIFY").exists(), verify_free_roles=tuple(s.words("VERIFY_FREE_ROLES")),
                       queue_max=s.get("DRIVE_VERIFY_QUEUE_MAX"), load_max=s.get("DRIVE_LOAD_PER_CORE_MAX"), wait_max=s.get("DRIVE_CPU_WAIT_MAX"))

    def _departments(self) -> frozenset:
        roster = self._settings.get("ROSTER")
        doc = self._state.read(roster) if roster else None
        depts = doc.get("departments") if isinstance(doc, dict) else None
        return frozenset(x["id"] for x in depts or [] if isinstance(x, dict) and x.get("id"))

    def _template(self) -> role_settings.Template:
        if self._template_cache is None:
            doc = self._settings.operating("model-policy") or {}
            if self._policy is not None:
                doc = {key: {f: v for f, v in (("model", m.model), ("effort", m.effort), ("skill", m.skill), ("enabled", m.enabled)) if v is not None}
                       for key, m in self._policy.entries().items()}
            conf = {key: self._settings.get(key) for key in role_settings.CONF_KEYS}
            self._template_cache = role_settings.template(doc, conf, workflows=self._settings.operating("workflows"))
        return self._template_cache

    def _board(self, role: str, context: str) -> Optional[role_settings.BoardRole]:
        """The role as the board `context` sees it; None without a board. SessionError 2: an unknown context or a `roles`
        block with a fault."""
        if not context:
            return None
        template = self._template()
        file = Path(self._settings.get("INSTANCE_DIR") or self._at.home) / "contexts" / f"{context}.json"
        if not _CONTEXT_ID.fullmatch(context) or context == "self" or not file.is_file():
            raise SessionError(f"unknown context: {context} (no $INSTANCE_DIR/contexts/{context}.json)", 2)
        skills = self._at.code / ".claude/skills"
        known = {p.name for p in skills.iterdir() if p.is_dir()} if skills.is_dir() else set()
        roles = role_settings.board_roles(context, self._state.read(file), template, known)
        if roles.faults:
            raise SessionError("invalid roles block: " + "; ".join(roles.faults), 2)
        key = template.for_role(role).key
        return next((b for b in template.on_board(roles) if b.key == key), None)

    def _role_state(self, role: str, context: str) -> str:
        board = self._board(role, context)
        return board.state if board else ("offInh" if self._template().for_role(role).enabled.value is False else "")

    def _scope(self, start: Start) -> "tuple[tuple[str, ...], str, str]":
        """(items, release, dept): what was declared, plus the thread's subject (a department's own chat is no item); the
        release of a `release-<x>` thread; else the one release the ledger records for its PR and issue items, if they agree."""
        items = list(start.items)
        subject = _TICK_SUFFIX.sub("", start.thread)
        if subject and not subject.startswith("dept-"):
            items.append(subject)
        release = start.release
        if subject.startswith("release-") and not release:
            release = subject[len("release-"):]
        items = sorted(set(items))
        if not release:
            mine = {i for i in items if _ITEM.fullmatch(i)}
            found = {e.release for e in self._db.sessions() if e.release and mine & set(e.items)} if mine else set()
            release = found.pop() if len(found) == 1 else ""
        return tuple(items), release, start.dept

    def _branch(self, cwd: str) -> str:
        try:
            return self._git(cwd).read("branch", "--show-current")
        except Exception:   # noqa: BLE001  (a folder that is no repository: no branch)
            return ""

    # ------------------------------------------------------------------ an improve-* in the cloud

    def _improve_where(self) -> str:
        doc = self._state.read(Path(self._settings.get("WORKERS_FILE") or self._at.home / "operating/workers.json"))
        return "cloud" if isinstance(doc, dict) and doc.get("improve_where") == "cloud" else "local"

    def _improve_prepare(self, role: str) -> str:
        """Its worktree `.worktrees/<role>` made in the home from `main`, its branch on origin; SessionError when not."""
        wt = self._at.home / ".worktrees" / role
        try:
            self._git(str(self._at.home)).worktree(wt, role, branch=True, base="main")
            inner = self._git(str(wt))
            why = inner.follow(role)
            if why and why.endswith("cannot fetch it from origin"):
                err = inner.push(role, role, expect=None)
                if err:
                    raise SessionError(f"{role} not launched in the cloud: its branch could not be pushed ({err})", 1)
            elif why:
                raise SessionError(f"{role} not launched in the cloud: {why}", 1)
        except GitError as e:
            raise SessionError(f"{role} not launched in the cloud: {e}", 1) from e
        return str(wt)


IMPROVE_TAIL = """

## En cloud (improve-<slug>)
This run's **Where: cloud**: you are in a Claude Code cloud session (your own VM), on a clone of the Guildery's repository,
on the branch `improve-<slug>` (`git switch improve-<slug>` if the session started on another one). `$GUILDERY_HOME`, its
runtime, the live services and `bin/land` do not exist here: what follows replaces every step above that names them
(the worktree in the home, the proof delivered in `<home>/bridge/review/`, landing).
- **Commit and push the branch**: `git push origin improve-<slug>`, one commit message line per change. Never push `main`,
  `release/*` or `auto/*` (a hook refuses), never a tag, never `--no-verify`, never another `core.hooksPath`.
- **Tests run here**, in this checkout: `bin/test --fast` from its root, and the smoke test AGENTS.md asks for (scripts run
  from a checkout resolve `GUILDERY_HOME` to it: an empty runtime, nothing live to reach). A change that touches `core/console2/`
  is built and judged by the landing, on the machine, not here.
- **You do not land.** The tick lands the branch from the machine once you have reported; do not try to merge it anywhere.
- **Report, once, as your last act**, when the branch is pushed (or when you cannot go on). Write `report.md`: its first line
  is `done`, or `BLOCKED: <the reason in one line>`, then what you changed and the checks you ran. If the card asks for a
  proof, `improve-<slug>.md` and its media `improve-<slug>-*` (what was run, what it showed, the test that covers the
  change) go with it. Then, from the repository's root:
```
repo=$PWD; out=$(mktemp -d); cp report.md improve-<slug>.md improve-<slug>-* "$out"/ 2>/dev/null
( cd "$out" && git init -q -b report/improve-<slug> && git config user.name "$(git -C "$repo" config user.name)" \\
  && git config user.email "$(git -C "$repo" config user.email)" && git add -A && git commit -qm "report improve-<slug>" \\
  && git push -q "$(git -C "$repo" remote get-url origin)" HEAD:refs/heads/report/improve-<slug> )
```
  Without that push the Guildery never learns you are done. After it, stop.
"""


def _improve_tail(role: str) -> str:
    return IMPROVE_TAIL.replace("<slug>", role.removeprefix("improve-"))


def _rolled(entry: SessionEntry, runs: Sequence[Run]) -> SessionEntry:
    status, ended, cost = d.rollup(runs)
    return replace(entry, status=status, ended_at=ended, cost_usd=cost)


def _instant(text: str) -> Optional[float]:
    """An ISO timestamp as epoch seconds (a naive one is Paris time); None when it is not one."""
    try:
        when = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return (when if when.tzinfo else when.replace(tzinfo=PARIS)).timestamp()


def _first_line(text: str) -> str:
    return next((l.strip() for l in text.splitlines() if l.strip()), "")


def _title(text: str) -> str:
    return text.encode()[:200].decode(errors="ignore").replace("\n", " ")


def caller_from(ledger: SqliteSessionStore, environ: Mapping[str, str]) -> Caller:
    """The caller an environment declares: GUILDERY_RUN_ID (a run of the ledger), else GUILDERY_SESSION_ID, resolved to its
    session and role; an id the ledger does not know is a session of no role; none at all: `Caller()` (unknown)."""
    run, sid = environ.get("GUILDERY_RUN_ID", ""), environ.get("GUILDERY_SESSION_ID", "")
    found = ledger.runs(id=run) if run else []
    entry = ledger.session(found[0].session) if found else (ledger.session(sid) if sid else None)
    if entry is not None:
        return Caller("session", entry.id, entry.role)
    return Caller("session", sid or run) if (sid or run) else Caller()


def sender_of(caller: Caller) -> str:
    """Who speaks (D9): a session its role's voice, the engine `engine`, the console (`engine:console`) and an undeclared
    caller (the Director at his terminal) `director`."""
    if caller.kind == "session":
        return session_life.sender_of("session", caller.role)
    if caller.kind == "engine":
        return session_life.sender_of("console" if caller.entry == "console" else "engine")
    return session_life.sender_of("console")


__all__ = ["Core", "Places", "SessionError", "Told", "caller_from", "sender_of"]
