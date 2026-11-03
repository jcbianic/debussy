"""sessions: the whole life of an agent session.

One place for what bin/guildery (`spawn`, `tell`, `stop`, `reconcile`, `_finish`, `_watch`, `deliver`)
and its readers (bin/console's /api/session, the gateway, bin/lib/factory.py) each did on their own:

  open(role, prompt, ...)   start a session, or resume one (`resume=<id>`): may it start (flag files,
                            quota), its model and effort by role, its budget and alert, its scope
                            (items, release, department), its record, then the run
  tell(id, message)         the Director's message to a session: queued while a run of it goes, one
                            resume with what waits once none does
  output(id)                what it did: the last steps of its transcript (200 in its last 8 MB), its
                            result, what it cost so far
  stop(id)                  end it now
  list(status, ...)         the records, newest first, those whose process died settled first
  wait(id, timeout_s)       until its run is over (settled as it ends)

A session is `runtime/sessions/<id>.json` (under `<id>.json.lock`, the lock bin/guildery's `update`
takes): the same fields as the ones bin/guildery writes, so the tick, the console and the gateway read
either. A resume is a new record (`resumed_from`) on the same Claude session (`session`). The agent
itself is a port (`repository.agent_runner.AgentRunner`): nothing here knows `claude`'s command line.

A run that ended is *settled* when it is next looked at (output, list, wait): its cost, turns, tokens,
result and context are copied from the stream into the record, the messages that waited for it are
delivered; a process that disappeared with no exit code is `lost`. A running record is also where the
budget alert fires (once: `budget_alert`, one mail to the governor).

Not here, still bash (bin/guildery): the queue of chantiers waiting for SPAWN_GAP_S and the machine,
the pool of improve-* sessions, cloud sessions, reaping what a session left running, the context
warning to the Director, the tick's follow-up and the review of a finished builder.
"""
from __future__ import annotations

import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

from guildery.domain import limits
from guildery.domain.policy import Policy
from guildery.repository.agent_runner import AgentRunner, Events, Launch, Ref, Step
from guildery.repository.settings import Settings
from guildery.repository.state_store import PARIS, StateStore
from guildery.service.ledger import Ledger

EFFORTS = ("low", "medium", "high", "xhigh", "max")
STEPS = 200                 # /api/session?id= of bin/console: the last 200 steps...
TAIL_BYTES = 8_000_000      # ...read in the last 8 MB of the transcript
RESULT_MAX = 2000
LOST = "lost"
_ITEM = re.compile(r"(pr|issue)-[0-9]+")
_TICK_SUFFIX = re.compile(r"-\d{8}-\d{6}$")
_LANE = re.compile(r"[A-Za-z0-9._-]{1,40}")
_NO_WORKFLOWS = {"version": 1, "threads": {}, "roles": [], "topic_owners": [], "issue_gestures": {}}   # only model-policy.json matters here
_TELL_PROMPT = "The Director wrote to you from the console (oldest first). Act on it, then end with a short answer to him (French, plain).\n"


class SessionError(Exception):
    """What stopped a verb. `code` is bin/guildery's exit code: 1 not found or the run did not start,
    2 invalid, 3 refused (the caller waits and does not retry), 4 busy (a run of that session goes)."""

    def __init__(self, reason: str, code: int = 1, cause: str = ""):
        super().__init__(reason)
        self.reason, self.code, self.cause = reason, code, cause


@dataclass(frozen=True)
class Session:
    """A record, typed (`raw`: every field as written)."""
    id: str
    role: str
    status: str                  # running | done | failed | stopped | lost
    agent: str
    model: str
    cwd: str
    title: str
    started_at: str
    ended_at: Optional[str]
    worker: bool
    scope: dict
    thread: str
    release: str
    resumed_from: str
    session: str                 # the Claude session it runs on
    transcript: Optional[str]
    pid: Optional[int]
    cost_usd: Optional[float]
    turns: Optional[int]
    budget_usd: Optional[float]
    alert_usd: Optional[float]
    budget_exceeded: Optional[float]
    result: str
    usage: Optional[dict]
    raw: dict = field(repr=False, compare=False, default_factory=dict)

    @property
    def running(self) -> bool:
        return self.status == "running"


@dataclass(frozen=True)
class Output:
    """What a session did. `cost_usd`: what it cost, or what its messages are worth so far while it
    runs; `result`: its final answer (empty while it runs); `live`: a run of it is going."""
    session: Session
    live: bool
    steps: tuple
    result: str
    cost_usd: Optional[float]
    turns: Optional[int]


@dataclass(frozen=True)
class Told:
    outcome: str                 # queued | resumed
    session: str                 # the Claude session addressed
    run: str = ""                # the record of the resume, when resumed


class Sessions:
    """The sessions of one home. `store`/`settings` read it, `runner` runs the agent, `ledger` gives
    the quota; `policy`: model and effort by role (from operating/model-policy.json when not given);
    `clock` returns an aware datetime, `sleep` is what `wait` pauses with."""

    def __init__(self, store: StateStore, settings: Settings, runner: AgentRunner, ledger: Ledger, *,
                 home: Path | str, policy: Policy | None = None,
                 clock: Callable[[], datetime] | None = None, sleep: Callable[[float], None] = time.sleep):
        self._store, self._settings, self._runner, self._ledger = store, settings, runner, ledger
        self._home = Path(home)
        self._policy = policy
        self._clock = clock or (lambda: datetime.now(PARIS))
        self._sleep = sleep
        runtime = Path(settings.get("RUNTIME") or self._home / "runtime")
        self._dir = Path(settings.get("SESSIONS") or runtime / "sessions")
        self._tell = runtime / "tell"
        self._mail = Path(settings.get("MAILBOXES") or runtime / "mailboxes")
        self._seen: dict[str, tuple[int, int, dict]] = {}   # file -> (mtime_ns, size, the record of a session that ended)

    # ------------------------------------------------------------------ open

    def open(self, role: str, prompt: str, *, cwd: str = "", model: str = "", effort: str = "",
             budget_usd: float | None = None, alert_usd: float | None = None, tools: str | None = None,
             thread: str = "", items: tuple = (), release: str = "", dept: str = "", resume: str = "",
             force: bool = False, force_unknown: bool = False) -> Session:
        """Start a session of `role` on `prompt`, or, with `resume=<id>`, continue that session in place
        (its cwd, model and scope unless given; refused while a run of it goes: use `tell`).
        `model`: scout | default | slow; `tools`: the tools it may use ("read,write", "": none).
        Raises SessionError: 2 invalid, 3 refused by the limits (a flag file, the quota, a release
        put on hold; `force` lifts only the pace, never a PAUSE, a hard stop, an unknown quota or
        NO_BUILD/NO_IMPROVE), 4 a run of that session goes."""
        if not role or role.startswith("-"):
            raise SessionError("refusing to spawn: role must not start with '-'", 2)
        if effort and effort not in EFFORTS:
            raise SessionError(f"unknown effort: {effort}", 2)
        if alert_usd is not None and alert_usd < 0:
            raise SessionError(f"invalid alert: {alert_usd}", 2)
        prev = self._record(self._resolve(resume)) if resume else None
        if prev is not None and prev.get("agent") == "claude-cloud":
            raise SessionError(f"refusing to resume {prev['id']}: a cloud session, it takes a message instead", 2)
        verdict = limits.allow(limits.Action("spawn", role=role, thread=thread, force=force, force_unknown=force_unknown),
                               self._snapshot())
        if isinstance(verdict, limits.Refused):
            raise SessionError(f"refusing to spawn {role}: {verdict.reason}; wait for it, don't retry", 3, verdict.cause)

        policy = self._model_of(role)
        model_role = model or policy[0] or (prev or {}).get("model_role") or "default"
        effort = effort or policy[1]
        if effort and effort not in EFFORTS:
            raise SessionError(f"unknown effort in model-policy.json for {role}: {effort}", 2)
        cwd = cwd or (prev or {}).get("cwd") or str(self._home)
        budget, alert = budget_usd, alert_usd
        if prev is not None and not _is_build(role):
            budget = budget if budget is not None else prev.get("budget_usd")
            alert = alert if alert is not None else prev.get("alert_usd")
        if _is_build(role):
            alert = self._settings.number("BUILD_ALERT_USD", 0) if self._settings.get("BUILD_ALERT_USD") else None
            if budget is None and self._settings.get("BUILD_HARD_USD"):
                budget = self._settings.number("BUILD_HARD_USD")
        elif alert is None and budget is None and self._settings.get("SESSION_BUDGET_USD"):
            budget = self._settings.number("SESSION_BUDGET_USD")
        model_id = self._settings.get(f"MODEL_{model_role}")
        if not model_id:
            raise SessionError(f"unknown model role: {model_role}", 2)

        key, osession, carry, transcript = "", "", "", None
        if prev is not None:
            key = prev.get("session") or prev["id"]
            busy = self._running_on(key)
            if busy:
                raise SessionError(f"session {key} is running ({busy}): tell it instead", 4)
            transcript = self._runner.events(self._ref(prev)).transcript if prev.get("agent") != "omp" else None
            if transcript:
                osession = key
            else:
                carry = _carry(prev)
        text = (carry + "\n" if carry else "") + prompt
        if not prompt.strip():
            raise SessionError("empty prompt", 2)

        scope = self._scope(prev, thread, items, release, dept)
        rel = scope.get("release") or self._release_of(scope)
        lane = rel.replace("/", "-") if rel.startswith(("auto/", "deps/")) else rel
        if lane and not thread and _LANE.fullmatch(lane) and (self._home / "operating/RELEASE_OFF" / lane).is_file():
            motif = _first_line((self._home / "operating/RELEASE_OFF" / lane).read_text(errors="replace"))
            raise SessionError(f"refusing to spawn {role}: release {lane} en pause (operating/RELEASE_OFF/{lane})"
                               + (f" : {motif}" if motif else "") + "; wait for the Director to relaunch it, don't retry", 3, "RELEASE_OFF")

        run_id = str(uuid.uuid4())
        prompt_file = self._dir / f"{run_id}.prompt.md"
        self._store.write(prompt_file, text.rstrip("\n") + "\n")
        record: dict[str, Any] = {
            "id": run_id, "role": role, "agent": "claude", "model": model_id, "model_role": model_role, "cwd": cwd,
            "title": _title(prompt), "scope": scope, "worker": limits.is_worker(role, thread, self._departments()),
            "budget_usd": budget, "status": "running", "started_at": self._now(), "pid": None,
            "session": osession or run_id, "transcript": transcript if osession else None}
        if prev is not None:
            record["resumed_from"] = prev["id"]
        if thread:
            record["thread"] = thread
        if effort:
            record["effort"] = effort
        if rel:
            record["release"] = rel
        if alert is not None:
            record["alert_usd"] = alert
        self._store.write(self._file(run_id), record)
        launch = Launch(run_id, prompt_file, cwd, model_id, str(self._home), effort, budget, tools)
        try:
            ref = self._runner.send(osession, launch) if osession else self._runner.start(launch)
        except Exception as e:   # the run did not start: the record ends failed, as bin/guildery's does
            self._update(run_id, lambda r: r.update(status="failed", ended_at=self._now(), result=f"launch failed: {e}"[:400]))
            raise SessionError(f"spawn of {role} failed: {e}", 1) from e
        record = self._update(run_id, lambda r: r.update(pid=ref.pid))
        return _session(record)

    # ------------------------------------------------------------------ tell

    def tell(self, id: str, message: str) -> Told:
        """The Director's message to a session (the console's « Écris à cette session »). It waits in
        runtime/tell/<session>/ while a run of that session goes, and is delivered as one resume
        (`open(..., resume=<its last run>, force=True)`) when none does. A conversation turn takes
        none (SessionError 2); neither does a cloud session (it is still bash's)."""
        rec = self._record(self._resolve(id))
        if not message.strip():
            raise SessionError("empty message", 2)
        if rec.get("thread"):
            raise SessionError("a conversation turn: answer it in its conversation", 2)
        if rec.get("agent") == "claude-cloud":
            raise SessionError("a cloud session takes its message through bin/guildery tell", 2)
        key = rec.get("session") or rec["id"]
        folder = self._tell / key
        with self._store.lock(self._tell / f"{key}.lock"):
            now = self._clock()
            stamp = int(now.strftime("%Y%m%d%H%M%S")) * 10**9 + now.microsecond * 1000   # date +%Y%m%dT%H%M%S%N, to the ns
            while (folder / f"{self._stamp(stamp)}.md").exists():
                stamp += 1   # two messages in the same instant keep their order
            name = self._stamp(stamp)
            self._store.write(folder / f"{name}.md", f"---\nfrom: director\nat: {self._now()}\nto: {rec['id']}\n---\n{message}\n")
            if self._running_on(key):
                return Told("queued", key)
            return self._deliver_locked(key)

    # ---------------------------------------------------------------- output

    def output(self, id: str, *, steps: int = STEPS, tail_bytes: int = TAIL_BYTES, settle: bool = True) -> Output:
        """A session's account: its record, the last `steps` steps of its transcript (read in its last
        `tail_bytes`), its result and its cost. A run still going is looked at first (settled if it
        ended; `settle=False`: a pure read, nothing is written, for a reader that only watches).
        Without a readable transcript: no steps."""
        rec = self._record(self._resolve(id))
        if settle:
            rec = self._refresh(rec)
        running = rec["status"] == "running"
        ev = self._runner.events(self._ref(rec), steps=steps, tail_bytes=tail_bytes) if running or steps > 0 else None
        found = tuple(ev.steps) if ev else ()
        if running:
            return Output(_session(rec), True, found, "", ev.summary.cost_est, ev.summary.turns or None)
        return Output(_session(rec), False, found, rec.get("result") or "", rec.get("cost_usd"), rec.get("turns"))

    # ------------------------------------------------------------------ stop

    def stop(self, id: str) -> Session:
        """End a session now: its record is `stopped`, its process group gets SIGTERM."""
        rid = self._resolve(id)
        rec = self._update(rid, lambda r: r.update(status="stopped", ended_at=self._now()))
        self._runner.stop(self._ref(rec))
        return _session(rec)

    # ------------------------------------------------------------------ list

    def list(self, *, status: str = "", workers: bool = False, limit: int = 0, settle: bool = True) -> list[Session]:
        """The records, newest first; `status`: only that one (running, done...), `workers`: only the
        chantiers; `limit`: at most that many. Sessions that say running while their process is gone
        are settled first (done or failed from their stream if they left an exit code, else lost;
        `settle=False`: the records as they stand, nothing is written)."""
        out = []
        for rec in self._records():
            if settle and rec.get("status") == "running":
                rec = self._refresh(rec)
            if (status and rec.get("status") != status) or (workers and rec.get("worker") is not True):
                continue
            out.append(rec)
        out.sort(key=lambda r: (r.get("started_at") or "", r.get("id") or ""), reverse=True)
        return [_session(r) for r in (out[:limit] if limit else out)]

    # ------------------------------------------------------------------ wait

    def wait(self, id: str, *, timeout_s: float | None = None, poll_s: float = 1.0) -> Session:
        """Until the session is no longer running (settled as its run ends); on timeout, as it stands."""
        rid = self._resolve(id)
        deadline = self._clock().timestamp() + timeout_s if timeout_s is not None else None
        while True:
            rec = self._refresh(self._record(rid))
            if rec["status"] != "running" or (deadline is not None and self._clock().timestamp() >= deadline):
                return _session(rec)
            self._sleep(poll_s)

    # ------------------------------------------------------------- internal

    def _now(self) -> str:
        return self._clock().isoformat(timespec="seconds")

    @staticmethod
    def _stamp(n: int) -> str:
        text = str(n)
        return f"{text[:8]}T{text[8:]}"

    def _file(self, id: str) -> Path:
        return self._dir / f"{id}.json"

    def _resolve(self, id: str) -> str:
        """A full id, or the one record an id prefix names."""
        if (self._dir / f"{id}.json").is_file():
            return id
        found = sorted(p.name[:-5] for p in self._dir.glob(f"{id}*.json")) if id else []
        if len(found) != 1:
            raise SessionError(f"no unique session: {id}", 1)
        return found[0]

    def _record(self, id: str) -> dict:
        rec = self._store.read(self._file(id))
        if not isinstance(rec, dict):
            raise SessionError(f"no readable record: {id}", 1)
        return rec

    def _records(self) -> list[dict]:
        out = []
        for p in self._dir.glob("*.json"):
            try:
                st = p.stat()
            except OSError:
                continue
            hit = self._seen.get(str(p))
            if hit and hit[:2] == (st.st_mtime_ns, st.st_size):
                out.append(hit[2])
                continue
            rec = self._store.read(p)
            if not isinstance(rec, dict) or not rec.get("id"):
                continue
            if rec.get("status") != "running":
                self._seen[str(p)] = (st.st_mtime_ns, st.st_size, rec)
            out.append(rec)
        return out

    def _update(self, id: str, change: Callable[[dict], Any]) -> dict:
        """Read-modify-write a record under its lock (bin/guildery's `update`): the new record."""
        path = self._file(id)
        with self._store.lock(path.with_name(path.name + ".lock")):
            rec = self._record(id)
            change(rec)
            self._store.write(path, rec)
        return rec

    @staticmethod
    def _ref(rec: dict) -> Ref:
        return Ref(rec["id"], rec.get("pid"), rec.get("session") or rec["id"], rec.get("transcript"))

    def _running_on(self, key: str) -> str:
        """The running record on that Claude session, if any."""
        return next((r["id"] for r in self._records() if r.get("status") == "running" and (r.get("session") or r.get("id")) == key), "")

    def _model_of(self, role: str) -> tuple[str, str]:
        """(model role, effort) the policy gives `role`; the builders' own settings (BUILD_MODEL,
        BUILD_EFFORT) over it."""
        if self._policy is None:
            self._policy = Policy.from_docs(self._settings.operating("workflows") or _NO_WORKFLOWS, self._settings.operating("model-policy") or {})
        m = self._policy.model_for(role)
        model, effort = (m.model or "", m.effort or "") if m else ("", "")
        if _is_build(role):
            model, effort = self._settings.get("BUILD_MODEL") or model, self._settings.get("BUILD_EFFORT") or effort
        return model, effort

    def _departments(self) -> frozenset:
        doc = self._store.read(self._settings.get("ROSTER")) if self._settings.get("ROSTER") else None
        depts = doc.get("departments") if isinstance(doc, dict) else None
        return frozenset(d["id"] for d in depts or [] if isinstance(d, dict) and d.get("id"))

    def _snapshot(self) -> limits.Snapshot:
        """What the limits read: the flag files, the quota (as Ledger reads it), guildery.conf's lists."""
        s = self._settings
        flags = {name: _first_line((self._home / rel).read_text(errors="replace"))
                 for name, rel in limits.FLAG_FILES.items() if (self._home / rel).is_file()}
        q = self._ledger.quota()
        reading = None
        if q.week is not None and q.fetched_at is not None:
            reading = limits.Quota(q.week.percent, q.week.resets_at.timestamp(), q.fetched_at.timestamp(),
                                   q.five_hour.percent if q.five_hour else None)
        until = _instant(s.get("PACE_UNTIL"))
        lim = limits.Limits(weekly_hard_pct=s.number("WEEKLY_HARD_PCT", 95), five_hour_hold_pct=s.number("FIVE_HOUR_HOLD_PCT", 90),
                            five_hour_frugal_pct=s.number("FIVE_HOUR_FRUGAL_PCT", 40), pace_until=until)
        budget = limits.Budget(week=self._level("BUDGET_WEEK"), five_hour=self._level("BUDGET_5H"))
        return limits.Snapshot(now=self._clock().timestamp(), flags=flags, quota=reading, limits=lim, budget=budget,
                               pause_allow=tuple(s.words("PAUSE_ALLOW")), quota_unknown_allow=tuple(s.words("QUOTA_UNKNOWN_ALLOW")),
                               departments=self._departments())

    def _level(self, prefix: str) -> Optional[limits.Level]:
        """One level of the Director's budget instruction (BUDGET_WEEK, BUDGET_5H and their _UNTIL, _CAP)."""
        until = _instant(self._settings.get(prefix + "_UNTIL"))
        mode = self._settings.get(prefix)
        if not mode or until is None:
            return None
        cap = self._settings.get(prefix + "_CAP").strip()
        return limits.Level(mode, until, float(cap) if cap.isdigit() else None)

    def _scope(self, prev: Optional[dict], thread: str, items: tuple, release: str, dept: str) -> dict:
        """What the session works on: what was declared, the thread's subject (a department's own chat
        is no item), then what the resumed session had."""
        its = list(items)
        subj = _TICK_SUFFIX.sub("", thread)
        if subj and not subj.startswith("dept-"):
            its.append(subj)
        release = release.removeprefix("release/")
        if subj.startswith("release-") and not release:
            release = subj[len("release-"):]
        scope = {k: v for k, v in (("items", sorted(set(its))), ("release", release), ("dept", dept)) if v not in ("", [])}
        if prev is not None:
            p = prev.get("scope") if isinstance(prev.get("scope"), dict) else {}
            merged = {**p, **scope, "items": sorted(set(p.get("items") or []) | set(scope.get("items") or []))}
            scope = {k: v for k, v in merged.items() if v != []}
        return scope

    def _release_of(self, scope: dict) -> str:
        """The release the ledger already records for the session's PR and issue items, when all agree
        on a single one; else none (no guessing)."""
        mine = {i for i in scope.get("items") or [] if _ITEM.fullmatch(i)}
        if not mine:
            return ""
        found = {r["scope"]["release"] for r in self._records()
                 if isinstance(r.get("scope"), dict) and r["scope"].get("release") and mine & set(r["scope"].get("items") or [])}
        return found.pop() if len(found) == 1 else ""

    # ------------------------------------------------------ settling a run

    def _refresh(self, rec: dict) -> dict:
        """A record that says running, brought up to date: the session and its transcript learnt, the
        alert fired; or, its process gone, settled (its exit code known) or lost."""
        if rec.get("status") != "running" or rec.get("agent") not in ("claude", "omp"):
            return rec
        ev = self._runner.events(self._ref(rec))
        if ev.alive:
            return self._watch(rec, ev)
        if ev.exit_code is not None:
            return self._settle(rec, ev)
        return self._lose(rec, ev)

    def _watch(self, rec: dict, ev: Events) -> dict:
        """bin/guildery _watch: learn the session and its transcript once known; alert once past alert_usd."""
        def learn(r: dict) -> None:
            if not r.get("transcript") and ev.transcript:
                r["session"], r["transcript"] = ev.session, ev.transcript
        alert = rec.get("alert_usd")
        fire = alert is not None and limits.budget_alert(ev.summary.cost_est, alert, bool(rec.get("budget_alert")))
        if not fire and (rec.get("transcript") or not ev.transcript):
            return rec
        def apply(r: dict) -> None:
            learn(r)
            if fire and not r.get("budget_alert"):
                r["budget_alert"] = ev.summary.cost_est
        rec = self._update(rec["id"], apply)
        if fire:
            self._alert_governor(rec, ev.summary.cost_est)
        return rec

    def _settle(self, rec: dict, ev: Events) -> dict:
        """bin/guildery _finish: what the run cost and said goes into the record, then what waited for it is delivered."""
        s, rc = ev.summary, ev.exit_code

        def apply(r: dict) -> None:
            if r.get("status") != "running":   # stopped (or settled by someone else) meanwhile: left as it is
                return
            if s.capped:
                r["budget_exceeded"] = s.cost
            r["status"] = "failed" if (s.error or r.get("budget_exceeded") or rc != 0) else "done"
            r["ended_at"], r["exit_code"], r["cost_usd"], r["turns"] = self._now(), rc, s.cost, s.turns
            if not r.get("transcript") and ev.transcript:
                r["session"], r["transcript"] = ev.session, ev.transcript
            if s.usage:
                r["usage"] = s.usage
            head = ""
            if r.get("budget_exceeded"):
                head = f"Stopped: budget cap reached (${_num_text(round(r['budget_exceeded'] * 100) / 100)} of ${_num_text(r.get('budget_usd'))}). "
            r["result"] = (head + s.result)[:RESULT_MAX]
            if ev.context:
                r["context_tokens"], r["model_id"], r["context_window"] = ev.context.tokens, ev.context.model or r.get("model"), ev.context.window
        rec = self._update(rec["id"], apply)
        self._deliver(rec)
        return rec

    def _lose(self, rec: dict, ev: Events) -> dict:
        """bin/guildery reconcile: the process is gone and left no exit code."""
        pid = rec.get("pid")
        why = [f"runner pid {pid} gone without finishing (killed: service restart, kill, OOM?)" if pid
               else "no runner pid recorded: spawn died before starting it",
               f"last run event {ev.last_event}" if ev.last_event else "the run wrote no event"]

        def apply(r: dict) -> None:
            if r.get("status") == "running":
                r["status"], r["ended_at"], r["lost_cause"] = LOST, self._now(), "; ".join(why)
        rec = self._update(rec["id"], apply)
        self._deliver(rec)
        return rec

    def _alert_governor(self, rec: dict, cost: float) -> None:
        """A session past its alert: one mail to the governor, who decides; the run goes on."""
        items = rec.get("scope", {}).get("items") or []
        text = (f"{rec['role']} (session {rec['id'][:8]}{', ' + ', '.join(items) if items else ''})"
                f" a passé {_usd(rec['alert_usd'])}, à {_usd(cost)} ; continue sauf si tu le stoppes (`bin/guildery stop {rec['id'][:8]}`)."
                + (f" Arrêt de sécurité à {_usd(rec['budget_usd'])}." if rec.get("budget_usd") else " Aucun arrêt de sécurité."))
        self._store.post(self._mail / "governor", "budget", text, f"budget-alert-{rec['id'][:8]}", headers={"at": self._now()})

    # -------------------------------------------------------------- delivery

    def _deliver(self, rec: dict) -> None:
        """After a run: resume its session with what waits, if anything does."""
        key = rec.get("session") or rec["id"]
        if not list(self._tell.glob(f"{key}/*.md")):
            return
        with self._store.lock(self._tell / f"{key}.lock"):
            try:
                self._deliver_locked(key)
            except SessionError:
                pass   # the messages stay queued

    def _deliver_locked(self, key: str) -> Told:
        msgs = sorted((self._tell / key).glob("*.md"))
        if not msgs or self._running_on(key):
            return Told("queued", key)
        runs = [r for r in self._records() if (r.get("session") or r.get("id")) == key]
        if not runs:
            raise SessionError(f"no run of session {key}", 1)
        last = max(runs, key=lambda r: (r.get("started_at") or "", r["id"]))
        parts = [_TELL_PROMPT]
        for m in msgs:
            meta, body = self._store.frontmatter(m.read_text(errors="replace"))
            parts.append(f"\n## {meta.get('at', '').split(' ')[0]}\n{body.rstrip(chr(10))}\n")
        new = self.open(last["role"], "".join(parts), resume=last["id"], force=True)
        sent = self._tell / key / "sent"
        for m in msgs:
            self._store.write(sent / m.name, m.read_bytes())
            m.unlink()
        return Told("resumed", key, new.id)


# ---------------------------------------------------------------- helpers

def _is_build(role: str) -> bool:
    return role == "build" or role.startswith("build-")


def _instant(text: str) -> Optional[float]:
    """An ISO timestamp as epoch seconds (a naive one is Paris time); None when it is not one."""
    try:
        d = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=PARIS)).timestamp()


def _first_line(text: str) -> str:
    return next((l.strip() for l in text.splitlines() if l.strip()), "")


def _title(prompt: str) -> str:
    return prompt.encode()[:200].decode(errors="ignore").replace("\n", " ")


def _num_text(x: Any) -> str:
    return "null" if x is None else (str(int(x)) if float(x) == int(x) else repr(float(x)))


def _usd(x: float) -> str:
    return f"{_num_text(round(x * 100) / 100)} $"


def _carry(prev: dict) -> str:
    """The start of a resume Claude Code cannot do (an omp record, or a transcript that is gone): the
    new session reads the old one's last result."""
    who = "omp" if prev.get("agent") == "omp" else "Claude Code"
    tr = prev.get("transcript") if prev.get("agent") == "omp" and prev.get("transcript") and Path(prev["transcript"]).is_file() else "gone"
    return (f"You continue {who} session {prev.get('session') or prev['id']} (role {prev.get('role')}), which Claude Code cannot resume here. "
            f"Its full transcript is {tr}; its last result:\n\n{prev.get('result') or '(none)'}\n\n---\n")


def _num(x: Any) -> Optional[float]:
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _session(r: dict) -> Session:
    return Session(
        id=r["id"], role=r.get("role") or "", status=r.get("status") or "", agent=r.get("agent") or "", model=r.get("model") or "",
        cwd=r.get("cwd") or "", title=r.get("title") or "", started_at=r.get("started_at") or "", ended_at=r.get("ended_at"),
        worker=r.get("worker") is True, scope=r["scope"] if isinstance(r.get("scope"), dict) else {}, thread=r.get("thread") or "",
        release=r.get("release") or "", resumed_from=r.get("resumed_from") or "", session=r.get("session") or r["id"],
        transcript=r.get("transcript"), pid=r.get("pid") if isinstance(r.get("pid"), int) else None, cost_usd=_num(r.get("cost_usd")),
        turns=r.get("turns") if isinstance(r.get("turns"), int) else None, budget_usd=_num(r.get("budget_usd")),
        alert_usd=_num(r.get("alert_usd")), budget_exceeded=_num(r.get("budget_exceeded")), result=r.get("result") or "",
        usage=r.get("usage") if isinstance(r.get("usage"), dict) else None, raw=r)
