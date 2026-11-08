"""sessions: the whole life of an agent session.

One place for what bin/guildery (`spawn`, `tell`, `stop`, `reconcile`, `_finish`, `_watch`, `deliver`)
and its readers (bin/console's /api/session, the gateway, bin/lib/factory.py) each did on their own:

  open(role, prompt, ...)   start a session, or resume one (`resume=<id>`): may it start (flag files,
                            quota, the gap between chantiers and the machine's load, the pool of improve-*
                            and card-* sessions, a release put on hold), its model and effort by role, its budget and
                            alert, its scope (items, release, department), its record, then the run (on the
                            machine, or `cloud=True` in Claude Code's cloud); a chantier that must wait goes
                            into runtime/spawn-queue/ (SessionError 3)
  tell(id, message)         the Director's message to a session: queued while a run of it goes, one
                            resume with what waits once none does; a cloud session gets it at once
  output(id)                what it did: the last steps of its transcript (200 in its last 8 MB), its
                            result, what it cost so far,
                            and its subagents (one per Agent call: type, task, tool counts, duration, last steps)
  stop(id)                  end it now (a cloud session: its record; the governor is told to archive it)
  list(status, ...)         the records, newest first, those whose process died settled first (what
                            `bin/guildery reconcile` did: the ones that vanished are `lost`)
  wait(id, timeout_s)       until its run is over

A session is `runtime/sessions/<id>.json` (under `<id>.json.lock`, the lock bin/guildery's `update`
takes): the same fields as the ones bin/guildery writes, so the tick, the console and the gateway read
either. A resume is a new record (`resumed_from`) on the same Claude session (`session`). The agent
itself is a port (`repository.agent_runner.AgentRunner`): nothing here knows `claude`'s command line.

The end of a run is settled by the run's own supervisor, the detached process that waits for claude: it calls
`control.finish` (cost, turns, tokens, result, `budget_exceeded`, context copied from the stream into the record;
what the session left running reaped, its place in the pool freed; the messages that waited for it delivered; the
Director warned of a full context; the tick's follow-up; the review of a finished builder), with no reader needed.
A reader (output, list, wait) that finds a run over and its record still running settles it the same way: a
fallback for a supervisor that died; a process that disappeared with no exit code is `lost`. A running record is
also where the budget alert fires (once: `budget_alert`, one mail to the governor).

The private modules beside it hold the rest: `_spawn_queue` (who may start now: gap, machine, queue, pool),
`_cloud` (the cloud builders and their watcher), `_followups` (what happens when a run ends; `control`, the
verbs the supervisor and the operator call by name).
"""
from __future__ import annotations

import json
import os
import re
import time
import uuid
from contextlib import nullcontext
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Mapping, Optional, Sequence

from guildery.domain import limits
from guildery.domain import session_life
from guildery.domain import role_settings
from guildery.domain.policy import Policy
from guildery.repository.agent_runner import AgentRunner, ClaudeCli, Events, Launch, Ref, Step
from guildery.repository.git import Git
from guildery.repository.github import GhCli, Github
from guildery.repository.host import Host, for_platform
from guildery.repository.settings import Settings
from guildery.repository.state_store import PARIS, StateStore
from guildery.service._cloud import Cloud
from guildery.service._followups import Control, Followups, run_shell
from guildery.service._session_mirror import SessionMirror
from guildery.service._spawn_queue import SpawnQueue
from guildery.service.ledger import Ledger
from guildery.service.proposal_flow import CONTEXT_ID
from guildery.service.switches import Switches, supervisor_caller

EFFORTS = ("low", "medium", "high", "xhigh", "max")
STEPS = 200                 # /api/session?id= of bin/console: the last 200 steps...
TAIL_BYTES = 8_000_000      # ...read in the last 8 MB of the transcript
RESULT_MAX = 2000
LOST = "lost"
_ITEM = re.compile(r"(pr|issue)-[0-9]+")
_TICK_SUFFIX = re.compile(r"-\d{8}-\d{6}$")
_LANE = re.compile(r"[A-Za-z0-9._-]{1,40}")
TELL_SENDERS = session_life.SENDERS   # who may write to a session through tell (one copy: domain/session_life)
_TELL_WHO = {"director": "the Director", "engine": "engine relay (the tick, not the Director)",
             "taskmaster": "supervisor note (advice, not the Director)", "boardmaster": "supervisor note (advice, not the Director)"}


_QUOTED = ("taskmaster", "boardmaster")   # the senders whose body is quoted line by line in a resume


def _tell_kinds(senders) -> set[str]:
    """The voices of a batch: the Director, the engine, a supervisor (a task-master and the Board Master speak alike)."""
    return {"taskmaster" if x == "boardmaster" else x for x in senders} or {"director"}


def _tell_header(senders, when: str = "oldest first") -> str:
    """The header of a delivered batch, by who wrote it: the Director's own words keep his header; a relay or a supervisor's
    note says it is not him; a mixed batch gets a neutral one and each section names its sender (`_TELL_WHO`)."""
    kinds = _tell_kinds(senders)
    if kinds == {"director"}:
        return f"The Director wrote to you from the console ({when}). Act on it, then end with a short answer to him (French, plain).\n"
    if kinds == {"engine"}:
        return (f"Engine relay, not the Director ({when}): the tick passes on what it read (the card's journal, bin/land). "
                "Act on it as the text says.\n")
    if kinds == {"taskmaster"}:
        return (f"Supervisor note, not the Director: advice, never an answer nor a Go ({when}). Weigh it, act on it if it holds, "
                "and keep waiting for the Director where he is awaited.\n")
    return (f"Messages for you ({when}), each section naming its sender: only « the Director » is the Director's word; a supervisor "
            "note is advice, never an answer nor a Go; an engine relay is the tick passing on what it read.\n")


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
    subagents: tuple = ()


@dataclass(frozen=True)
class Told:
    outcome: str                 # queued | resumed | held (tell(hold=True): the message waits, its resume refused)
    session: str                 # the Claude session addressed
    run: str = ""                # the record of the resume, when resumed
    cause: str = ""              # held: the cause of the refusal (PAUSE, POOL, ahead-of-pace...)
    reason: str = ""             # held: its sentence


def _prices(settings: Settings, lenient: bool) -> dict:
    """MODEL_PRICES (a JSON object in guildery.conf). Strict (the supervisor's): a malformed table raises, so that a typo never
    turns the cost guards blind without a word. Lenient (a reader's service, which settles nothing): {} when it is not an object,
    the runs it shows are unpriced rather than the console not starting."""
    try:
        prices = json.loads(settings.get("MODEL_PRICES") or "{}")
    except ValueError:
        if not lenient:
            raise
        return {}
    return prices if isinstance(prices, dict) or not lenient else {}


class Sessions:
    """The sessions of one home. `store`/`settings` read it, `runner` runs the agent, `ledger` gives
    the quota; `policy`: model and effort by role (from core/etc/model-policy.json when not given);
    `clock` returns an aware datetime, `sleep` is what `wait` pauses with."""

    def __init__(self, store: StateStore, settings: Settings, runner: AgentRunner, ledger: Ledger, *,
                 home: Path | str, policy: Policy | None = None,
                 clock: Callable[[], datetime] | None = None, sleep: Callable[[float], None] = time.sleep,
                 code: Path | str | None = None, host: Host | None = None, github: Github | None = None, git: Callable[[str], Git] = Git,
                 shell: Callable[..., "tuple[int, str]"] = run_shell, alive: Callable[[int], bool] | None = None,
                 environ: Mapping[str, str] | None = None, warn: Callable[[str], None] = lambda text: None):
        """`home`: the state (runtime/, operating/, bridge/), `code`: the tree whose bin/ holds the scripts; `host`: the machine's load for the gate of a new chantier (none: not read); `github`: the cloud watcher's
        and the review's reads; `git(cwd)`: a checkout; `shell(argv)`: runs a command of the Guildery (bin/tick,
        bin/pr-review) for (code, output); `alive(pid)`; `environ`: what a send reads its caller from; `warn`:
        where the notices meant for the caller's stderr go."""
        self._store, self._settings, self._runner, self._ledger = store, settings, runner, ledger
        self._home = Path(home)
        self._code = Path(code) if code else self._home   # where bin/ is (the tree), the home being the state
        self._policy = policy
        self._role_template: Optional[role_settings.Template] = None
        self._clock = clock or (lambda: datetime.now(PARIS))
        self._sleep = sleep
        self._host, self._github, self._git, self._shell = host, github, git, shell
        self._alive, self._environ, self._warn = alive or _alive, environ if environ is not None else {}, warn
        self._runtime = runtime = Path(settings.get("RUNTIME") or self._home / "runtime")
        self._dir = Path(settings.get("SESSIONS") or runtime / "sessions")
        self._logs = Path(settings.get("LOGS") or runtime / "logs")
        self._tell = runtime / "tell"
        self._mail = Path(settings.get("MAILBOXES") or runtime / "mailboxes")
        self._inbox = Path(settings.get("INBOX") or self._home / "bridge/inbox")
        self._outbox = Path(settings.get("OUTBOX") or self._home / "bridge/outbox")
        self._seen: dict[str, tuple[int, int, dict]] = {}   # file -> (mtime_ns, size, the record of a session that ended)
        self._queue = SpawnQueue(store, settings, host, self._records, runtime=runtime, home=self._home, clock=self._clock, alive=self._alive)
        self._cloud = Cloud(self)
        self._followups = Followups(self)
        self._mirror = SessionMirror(self)
        self.control = Control(self)

    @classmethod
    def for_tree(cls, code_root: Path | str, environ: Mapping[str, str] | None = None,
                 warn: Callable[[str], None] = lambda text: None, *, supervised: bool = True) -> "Sessions":
        """The service on the real adapters (bin/guildery's own): guildery.conf of the tree `code_root` (its GUILDERY_HOME
        the state), `claude` and `gh` of the PATH, git, this machine's host and service manager. The runs it starts call
        back `<code_root>/bin/guildery` (the supervisor's `_watch` and `_finish`, the cloud watcher).
        `supervised=False`: a reader's service (the console's gateway, which settles nothing itself): the runs do not call
        back bin/guildery and no host is read for the gate of a new chantier. A malformed MODEL_PRICES leaves its runs unpriced
        (supervised: it raises, as bin/guildery always did)."""
        env = dict(os.environ if environ is None else environ)
        code_root = Path(code_root)
        settings = Settings.load(code_root, env)
        state = Path(settings.get("GUILDERY_HOME") or code_root)
        store = StateStore(state)
        runtime = Path(settings.get("RUNTIME") or state / "runtime")
        omp = env.get("PI_CODING_AGENT_DIR") or str(Path(env.get("HOME", "~")).expanduser() / ".omp/agent")
        runner = ClaudeCli(settings.get("LOGS") or runtime / "logs", settings.get("CLAUDE_DIR") or Path("~/.claude").expanduser(),
                           _prices(settings, lenient=not supervised), omp_dir=omp, control=[str(code_root / "bin/guildery")] if supervised else None)
        return cls(store, settings, runner, Ledger(store, settings, home=state, git=Git(state, timeout=10)), home=state, code=code_root,
                   host=for_platform(state) if supervised else None, github=GhCli(settings.get("PRODUCT_REPO"), ttl=0), environ=env, warn=warn)

    # ------------------------------------------------------------------ open

    def open(self, role: str, prompt: str, *, cwd: str = "", model: str = "", effort: str = "",
             budget_usd: float | None = None, alert_usd: float | None = None, tools: str | None = None,
             thread: str = "", items: tuple = (), release: str = "", dept: str = "", resume: str = "",
             force: bool = False, force_unknown: bool = False, cloud: bool = False, queued: str = "",
replay: Sequence[str] = (), context: str = "", permissions: dict | None = None, resident: str = "",
             identity: str = "", board: str = "") -> Session:
        """Start a session of `role` on `prompt`, or, with `resume=<id>`, continue that session in place
        (its cwd, model and scope unless given; refused while a run of it goes: use `tell`).
        `model`: scout | default | slow; `tools`: the tools it may use ("read,write", "": none).
        `cloud`: a builder in Claude Code's cloud, from `cwd` (a checkout whose branch is on GitHub): never held by
        the gap, the machine or the queue, no budget cap. A new improve-* without `cwd` goes there too when
        operating/workers.json says `improve_where: cloud` (its worktree and branch are made here: _improve_cloud). `queued`: the start of a waiting entry of
        runtime/spawn-queue/ (bin/spawn-drain): held again, it stays there, not queued twice. `replay`: the
        options (the caller's words) a queued start replays. `context`: the board (a production context,
        `$INSTANCE_DIR/contexts/<id>.json`) the session works for, which a resume inherits: the model, effort and budget its `roles`
        block gives the role apply (below an explicit flag, above the template), its `skill` is only validated, and a role
        disabled there (or by the template, unless the board re-enables it) does not start.
        `board`: the product board a card-<id> works for (limits.Action.board; NO_IMPROVE holds only the Guildery's), recorded and
        inherited by a resume; none (or a record from before) is the Guildery's. It changes nothing of the run's model, effort or budget.
        `permissions`: Claude Code's permissions (deny rules, additionalDirectories) for its runs, recorded and inherited by a resume.
        `resident`: the path of a FIFO the run stays open on (agent_runner.feed writes its next turns); not with `resume` or `cloud` (SessionError 2).
        `identity`: the identity the run belongs to (service/identities.py), written in its record (a resume inherits its run's);
        a closed identity (memory/log/identities/, docs/operating/session-module.md § 10) is neither started, resident included, nor
        resumed: 3 CLOSED, before any other guard.
        Raises SessionError: 2 invalid (an unknown context, a bad `roles` block); 3 refused: a role disabled (cause ROLE_OFF),
        or by the limits (a flag file, the quota, a release put on hold, a full pool: its Go is queued; a chantier that must
        wait for the gap, the machine or the ones before it: it is queued; `force` lifts only the pace and the queue, never a
        PAUSE, a hard stop, an unknown quota or NO_BUILD/NO_IMPROVE); 4 a run of that session goes (or a cloud session may
        still work that branch)."""
        if not role or role.startswith("-"):
            raise SessionError("refusing to spawn: role must not start with '-'", 2)
        if effort and effort not in EFFORTS:
            raise SessionError(f"unknown effort: {effort}", 2)
        if alert_usd is not None and alert_usd < 0:
            raise SessionError(f"invalid alert: {alert_usd}", 2)
        prev = self._record(self._resolve(resume)) if resume else None
        identity = identity or str((prev or {}).get("identity") or "")
        self._closure_guard(identity or session_life.name_of(role, thread), "open")
        if resume and (cloud or (prev or {}).get("agent") == "claude-cloud"):
            raise SessionError(f"refusing to resume {prev['id']}: a cloud session, it takes a message instead: guildery tell {prev['id']} -- …", 2)
        if resident and (resume or cloud):
            raise SessionError("refusing a resident session with resume or cloud: it is a new local run", 2)
        context, role_board = self._board(role, context or (prev or {}).get("context") or "")
        board = board or (prev or {}).get("board") or ""
        verdict = limits.allow(limits.Action("spawn", role=role, thread=thread, force=force, force_unknown=force_unknown,
                                             board=limits.board_of(board)),
                               self._snapshot())
        if isinstance(verdict, limits.Refused):
            raise SessionError(f"refusing to spawn {role}: {verdict.reason}; wait for it, don't retry", 3, verdict.cause)
        mark: Optional[Path] = None
        if role.startswith(("improve-", "card-")):
            workers = sum(1 for r in self._records() if r.get("status") == "running" and r.get("worker") is True)
            mark, why = self._queue.pool_admit(role, workers, os.getpid())
            if mark is None:
                raise SessionError(f"refusing to spawn {role}: {why}", 3, "POOL")
        try:
            if role.startswith("improve-") and prev is None and not cwd and (cloud or self._cloud.improve_wanted()):
                # An improvement goes to Claude Code's cloud when workers.json says so (improve_where), or when asked:
                # its worktree and branch are made here, the session started from them (_improve_cloud).
                cwd, prompt = self._cloud.improve_prepare(role, prompt)
                cloud = True
            return self._open(role, prompt, cwd, model, effort, budget_usd, alert_usd, tools, thread, items, release, dept,
prev, force, cloud, queued, replay, mark, context, role_board, permissions, resident, identity, board)
        except BaseException:
            if mark is not None:
                mark.unlink(missing_ok=True)
            raise

    def _open(self, role, prompt, cwd, model, effort, budget_usd, alert_usd, tools, thread, items, release, dept,
prev, force, cloud, queued, replay, mark, context, role_board, permissions=None, resident="", identity="", board="") -> Session:
        permissions = permissions or (prev or {}).get("permissions")
        template = self._template()
        setting = template.for_role(role)
        policy_model = "" if setting.model == template.for_role("").model else setting.model.value   # "": the engine's default, a resume keeps its own
        over = {name: f.value for name, f in (("model", role_board.model), ("effort", role_board.effort), ("budget_usd", role_board.budget)) if f.state == "over"} if role_board else {}
        model_role = model or over.get("model") or policy_model or (prev or {}).get("model_role") or "default"
        effort = effort or over.get("effort") or setting.effort.value or ""
        if effort and effort not in EFFORTS:
            raise SessionError(f"unknown effort in model-policy.json for {role}: {effort}", 2)
        cwd = cwd or (prev or {}).get("cwd") or str(self._home)
        budget, alert = budget_usd, alert_usd
        if prev is not None and not _is_build(role):
            budget = budget if budget is not None else prev.get("budget_usd")
            alert = alert if alert is not None else prev.get("alert_usd")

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
        # A branch whose cloud session may still be working is not started again: two sessions would write it.
        if cloud:
            live = self._cloud.live(cwd)
            if live:
                sid, url = live.split(" ", 1)
                branch = self._git(cwd).read("branch", "--show-current")
                raise SessionError(f"refusing to start {branch} in the cloud again: the cloud session of record {sid} may still live and write it "
                                   f"({url}). guildery tell {sid} -- … to go on with it; or archive it on claude.ai/code, then guildery archived {sid}", 4)
        if _is_build(role):
            alert = setting.alert.value if setting.alert else None
            if budget is None:
                budget = over.get("budget_usd", setting.budget.value)
        elif alert is None and budget is None:   # a launcher's own number (`--budget`) comes by its flag: the board's, else the session default here
            budget = over.get("budget_usd", template.for_role("").budget.value)
        if cloud:   # the account's own model, no cost reading here: no cap, no alert, no effort
            budget, alert, effort = None, None, ""
        model_id = self._settings.get(f"MODEL_{model_role}")
        if not model_id:
            raise SessionError(f"unknown model role: {model_role}", 2)
        text = (carry + "\n" if carry else "") + prompt

        gated = not force and not cloud and limits.is_worker(role, thread, self._departments())
        with (self._queue.hold() if gated else nullcontext()):
            if gated:
                self._gate(role, prompt, queued, replay)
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
                "id": run_id, "role": role, "agent": "claude-cloud" if cloud else "claude", "model": "cloud" if cloud else model_id,
                "model_role": model_role, "cwd": cwd, "title": _title(prompt), "scope": scope,
                "worker": limits.is_worker(role, thread, self._departments()),
                "budget_usd": budget, "status": "running", "started_at": self._now(), "pid": None,
                "session": None if cloud else (osession or run_id), "transcript": transcript if osession else None}
            if prev is not None:
                record["resumed_from"] = prev["id"]
            if context:
                record["context"] = context
            if board:
                record["board"] = board
            if resident:
                record["resident"] = resident
            if identity:
                record["identity"] = identity
            if thread:
                record["thread"] = thread
            if effort:
                record["effort"] = effort
            if rel:
                record["release"] = rel
            if alert is not None:
                record["alert_usd"] = alert
            if permissions:
                record["permissions"] = permissions
            self._store.write(self._file(run_id), record)   # this start is on record: the next gate sees it
            self._mirror.opened(record, prev)
        if cloud:
            started = self._cloud.start(run_id)
            self._mirror.started(started)
            if mark is not None and started.get("pid"):
                self._queue.pool_adopt(mark, started["pid"])   # an improve-* in the cloud keeps its place: the watcher's pid
            return _session(started)
        launch = Launch(run_id, prompt_file, cwd, model_id, str(self._home), effort, budget, tools, permissions, resident or None)
        try:
            ref = self._runner.send(osession, launch) if osession else self._runner.start(launch)
        except Exception as e:   # the run did not start: the record ends failed, as bin/guildery's does
            self._mirror.ended(self._update(run_id, lambda r: r.update(status="failed", ended_at=self._now(), result=f"launch failed: {e}"[:400])))
            raise SessionError(f"spawn of {role} failed: {e}", 1) from e
        if mark is not None and ref.pid:
            self._queue.pool_adopt(mark, ref.pid)   # the marker names the runner now, whose end frees it
        record = self._update(run_id, lambda r: r.update(pid=ref.pid))
        self._mirror.started(record)
        return _session(record)

    def _board(self, role: str, context: str) -> "tuple[str, Optional[role_settings.BoardRole]]":
        """The role as the board `context` sees it (`$INSTANCE_DIR/contexts/<context>.json`), None without a board, and the
        role's refusal when it is off: the template's own `enabled: false` applies with no board too. SessionError 2: an
        unknown context or a `roles` block with a fault (refused whole), 3 ROLE_OFF: the role does not start there."""
        template = self._template()
        setting = template.for_role(role)
        board: Optional[role_settings.BoardRole] = None
        if context:
            file = Path(self._settings.get("INSTANCE_DIR") or self._home) / "contexts" / f"{context}.json"
            if not CONTEXT_ID.match(context) or context == "self" or not file.is_file():
                raise SessionError(f"unknown context: {context} (no $INSTANCE_DIR/contexts/{context}.json)", 2)
            skills = self._code / ".claude/skills"
            known = {p.name for p in skills.iterdir() if p.is_dir()} if skills.is_dir() else set()
            roles = role_settings.board_roles(context, self._store.read(file), template, known)
            if roles.faults:
                raise SessionError("invalid roles block: " + "; ".join(roles.faults), 2)
            board = next((b for b in template.on_board(roles) if b.key == setting.key), None)
        state = board.state if board else "offInh" if setting.enabled.value is False else ""
        if state in ("off", "offInh"):
            why = (f"rôle désactivé dans le board {context}" if state == "off" else
                   "rôle désactivé par le modèle (core/etc/model-policy.json enabled: false)"
                   + (f", pas réactivé dans le board {context}" if context else ""))
            raise SessionError(f"refusing to spawn {role}: {why}", 3, "ROLE_OFF")
        return context, board

    def _gate(self, role: str, prompt: str, queued: str, replay: Sequence[str]) -> None:
        """A chantier waits its turn: first come, first served; a release-manager-* (its wakes follow a release's
        failures) skips the queue's depth, not the gate. SessionError 3 when it must wait."""
        q = self._queue
        waiting = 0 if (queued or role.startswith("release-manager-")) else q.waiting()
        why = f"file de démarrage non vide ({waiting} en attente avant lui)" if waiting > 0 else q.gate(role)
        if not why:
            return
        if queued:
            raise SessionError(f"refusing to spawn {role}: {why}; it stays in runtime/spawn-queue/{queued.rsplit('/', 1)[-1]}", 3, "QUEUED")
        if not prompt.strip():
            raise SessionError("empty prompt", 2)
        try:
            name = q.enqueue(role, prompt, why, replay, self._environ.get("GUILDERY_SESSION_ID", ""), os.getpid())
        except OSError:
            raise SessionError(f"refusing to spawn {role}: {why}, and runtime/spawn-queue/ unwritable", 1) from None
        raise SessionError(f"spawn of {role} en attente (runtime/spawn-queue/{name}.json): {why}. Le tick le démarre à son tour, "
                           "le plus ancien d'abord, dès que SPAWN_GAP_S est passé et que la machine suit : ne le relance pas, ne le force pas", 3, "QUEUED")

    # ------------------------------------------------------------------ tell

    def tell(self, id: str, message: str, sender: str = "director", *, awaited: bool = True, hold: bool = False) -> Told:
        """A message to a session: the Director's (the console's « Écris à cette session »), or from `sender`, one of TELL_SENDERS
        (the engine's relay, a supervisor's note; another is SessionError 2), named in its front matter and in the resume's header.
        It waits in runtime/tell/<session>/ while a run of that session goes, and is delivered as one resume
        (`open(..., resume=<its last run>, force=True)`) when none does. A conversation turn takes
        none (SessionError 2); a cloud session takes it at once (queued into it by Claude Code). A supervisor's session (the
        caller's GUILDERY_SESSION_ID naming a tm-*, boardmaster or dispatch-* record) never speaks as the Director (SessionError 3).
        A session whose identity is closing or closed takes none (SessionError 3 CLOSED, nothing written: § 10 of
        docs/operating/session-module.md). `awaited=False` (`awaited: false` in its front matter): nobody waits on it, its resume does
        not lift the pace and the queue unless another message of the batch is awaited. `hold=True`: a resume refused after the
        message is written is `Told("held", cause=, reason=)` instead of a SessionError (the message waits)."""
        if sender not in TELL_SENDERS:
            raise SessionError(f"sender: one of {'|'.join(TELL_SENDERS)}", 2)
        who = supervisor_caller(self._home, self._environ, self._settings) if sender == "director" else None
        if who:
            raise SessionError(f"refusing to tell as the Director: {who} is a supervisor, its word is never the Director's", 3, "supervisor")
        rec = self._record(self._resolve(id))
        if not message.strip():
            raise SessionError("empty message", 2)
        if rec.get("thread"):
            raise SessionError("a conversation turn: answer it in its conversation", 2)
        self._closure_guard(str(rec.get("identity") or "") or session_life.name_of(rec.get("role") or ""), "tell")
        if rec.get("agent") == "claude-cloud":
            return self._cloud.tell(rec, message, sender)
        key = rec.get("session") or rec["id"]
        folder = self._tell / key
        with self._store.lock(self._tell / f"{key}.lock"):
            now = self._clock()
            stamp = int(now.strftime("%Y%m%d%H%M%S")) * 10**9 + now.microsecond * 1000   # date +%Y%m%dT%H%M%S%N, to the ns
            while (folder / f"{self._stamp(stamp)}.md").exists():
                stamp += 1   # two messages in the same instant keep their order
            name = self._stamp(stamp)
            quiet = "" if awaited else "awaited: false\n"
            self._store.write(folder / f"{name}.md", f"---\nfrom: {sender}\nat: {self._now()}\nto: {rec['id']}\n{quiet}---\n{message}\n")
            if self._running_on(key):
                return Told("queued", key)
            try:
                return self._deliver_locked(key)
            except SessionError as e:
                if not hold:
                    raise
                return Told("held", key, cause=e.cause, reason=e.reason)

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
        subs = tuple(ev.subagents) if ev else ()
        if running:
            return Output(_session(rec), True, found, "", ev.summary.cost_est, ev.summary.turns or None, subs)
        return Output(_session(rec), False, found, rec.get("result") or "", rec.get("cost_usd"), rec.get("turns"), subs)

    # ------------------------------------------------------------------ stop

    def stop(self, id: str) -> Session:
        """End a session now: its record is `stopped`, its process group gets SIGTERM. A cloud session goes on on
        claude.ai/code until archived there: its watcher only is stopped, the governor and `warn` get its URL."""
        rid = self._resolve(id)
        rec = self._update(rid, lambda r: r.update(status="stopped", ended_at=self._now()))
        self._mirror.ended(rec)
        self._runner.stop(self._ref(rec))
        self._cloud.notice(rec, "arrêtée par stop")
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

    def reconcile(self) -> list[str]:
        """`bin/guildery reconcile`: settle the sessions whose process died; the ids of the ones that turned out `lost`."""
        before = {s.id for s in self.list(settle=False, status="running")}
        self.list()
        return [s.id for s in sorted(self.list(settle=False, status="lost"), key=lambda s: s.id) if s.id in before]

    PS_FORMAT = "%-8s %-10s %-9s %-7s %-8s %-19s %-16s %s"

    def ps(self, *, every: bool = False, workers: bool = False) -> list[str]:
        """`bin/guildery ps` without its header: one line per running session (`every`: all of them), the chantiers only
        with `workers`, oldest first. The records as they stand: a read, nothing is written."""
        def cell(x) -> str:
            return "" if x is None else str(x)

        def num(x) -> str:
            x = 0 if x is None else x
            return str(int(x)) if isinstance(x, float) and x == int(x) else str(x)

        rows = []
        for s in self.list(settle=False):
            r = s.raw
            if not (every or r.get("status") == "running") or (workers and r.get("worker") is not True):
                continue
            items = (r.get("scope") or {}).get("items") or [] if isinstance(r.get("scope"), dict) else []
            rows.append([cell(r["id"])[:8], cell(r.get("role")), cell(r.get("status")), cell(r.get("model")),
                         num(r.get("cost_usd") or 0)[:6], cell(r.get("started_at"))[:19], ",".join(map(str, items)) or "-",
                         cell(r.get("title"))[:50]])
        return [self.PS_FORMAT % tuple(cols) for cols in sorted(rows, key=lambda c: "\t".join(c[5:]))]

    def saturation(self, role: str = "") -> str:
        """guildery.conf's machine_saturation: why the machine does not keep up, "" when it does."""
        return self._queue.saturation(role)

    def pool(self):
        """guildery.conf's pool_counts: the improve-* running, the Go waiting, and the chantiers' cap that follows."""
        return self._queue.pool()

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

    def _closure_guard(self, name: str, path: str) -> None:
        """§ 10 of docs/operating/session-module.md: SessionError 3 CLOSED when the identity `name` (memory/log/identities/<name>.json,
        or closed/) refuses `path` (session_life.wake_refusal); an unreadable file fails closed. Read without a lock: the writes are
        atomic. A name that is none (an old record, an odd role) is not guarded."""
        try:
            session_life.parse(name)
        except ValueError:
            return
        base = self._home / session_life.IDENTITIES
        for f in (base / "closed" / f"{name}.json", base / f"{name}.json"):
            if f.exists():
                found = session_life.identity_of(self._store.read(f))
                why = session_life.wake_refusal(found, path, unreadable=found is None)
                if why:
                    raise SessionError(f"{why}; don't retry", 3, "CLOSED")
                return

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

    def _template(self) -> role_settings.Template:
        """The settings of every role (domain/role_settings): model, effort and budget a start takes when no flag gives them.
        Built once; the builders' own settings are guildery.conf's BUILD_*, which the console writes from operating/workers.json."""
        if self._role_template is None:
            doc = self._settings.operating("model-policy") or {}
            if self._policy is not None:   # given: its entries, back as the document they come from
                doc = {key: {f: v for f, v in (("model", m.model), ("effort", m.effort), ("skill", m.skill), ("enabled", m.enabled)) if v is not None}
                       for key, m in self._policy.entries().items()}
            conf = {key: self._settings.get(key) for key in role_settings.CONF_KEYS}
            self._role_template = role_settings.template(doc, conf, workflows=self._settings.operating("workflows"))
        return self._role_template

    def _departments(self) -> frozenset:
        doc = self._store.read(self._settings.get("ROSTER")) if self._settings.get("ROSTER") else None
        depts = doc.get("departments") if isinstance(doc, dict) else None
        return frozenset(d["id"] for d in depts or [] if isinstance(d, dict) and d.get("id"))

    def _snapshot(self) -> limits.Snapshot:
        """What the limits read: the flag files, the quota (as Ledger reads it), guildery.conf's lists."""
        s = self._settings
        flags = Switches(self._home, s, self._runtime).flags()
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
        if rec.get("status") != "running":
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

    def _settle(self, rec: dict, ev: Events, rc: Optional[int] = None) -> dict:
        """bin/guildery _finish: what the run cost and said goes into the record (a record whose agent is neither claude nor
        omp only gets its end), then the follow-ups run (`Followups.ended`), by whoever found the record still running."""
        s = ev.summary
        rc = ev.exit_code if rc is None else rc
        ended = []

        def apply(r: dict) -> None:
            if r.get("status") != "running":   # stopped (or settled by someone else) meanwhile: left as it is
                return
            ended.append(True)
            if r.get("agent") not in ("claude", "omp"):
                legacy = self._store.read(self._logs / f"{r['id']}.json")   # a Claude Code run from before the omp cutover (2026-10-02)
                r["status"], r["ended_at"], r["exit_code"] = ("done" if rc == 0 else "failed"), self._now(), rc
                if isinstance(legacy, dict):
                    cost = _num(legacy.get("total_cost_usd")) or 0
                    if legacy.get("is_error"):
                        r["status"] = "failed"
                    r["cost_usd"], r["turns"] = cost, legacy.get("num_turns")
                    if isinstance(legacy.get("usage"), dict):
                        u = legacy["usage"]
                        r["usage"] = {"in": u.get("input_tokens") or 0, "out": u.get("output_tokens") or 0,
                                      "cacheRead": u.get("cache_read_input_tokens") or 0,
                                      "cacheWrite": u.get("cache_creation_input_tokens") or 0, "costUsd": cost}
                        if _num(legacy.get("num_turns")) is not None:
                            r["usage"]["turns"] = legacy["num_turns"]
                    r["result"] = (legacy.get("result") or "")[:RESULT_MAX]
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
        if ended:
            self._mirror.ended(rec)
            self._followups.ended(rec)
        return rec

    def _lose(self, rec: dict, ev: Events) -> dict:
        """bin/guildery reconcile: the process is gone and left no exit code."""
        cause = self._lost_cause(rec, ev)

        def apply(r: dict) -> None:
            if r.get("status") == "running":
                r["status"], r["ended_at"], r["lost_cause"] = LOST, self._now(), cause
        rec = self._update(rec["id"], apply)
        self._mirror.ended(rec)
        self._deliver(rec)
        self._cloud.notice(rec, "son veilleur a disparu (lost)")
        return rec

    def _lost_cause(self, rec: dict, ev: Events) -> str:
        """Why a run vanished without finishing (AIR, committee 2026-10-04): facts only, read where the record is
        settled: the host rebooted after the start, the runner's pid, the last event the run wrote and when, the tail
        of its stderr."""
        pid, parts = rec.get("pid"), []
        started = _instant(rec.get("started_at") or "") or 0
        boot = self._host.boot_time() if self._host is not None else None
        if boot is not None and boot.timestamp() > started:
            parts.append(f"host rebooted at {boot.strftime('%Y-%m-%d %H:%M:%S')} after the start")
        elif not pid:
            parts.append("no runner pid recorded: spawn died before starting it")
        else:
            parts.append(f"runner pid {pid} gone without _finish (killed: service restart, kill, OOM?)")
        out, err = self._logs / f"{rec['id']}.jsonl", self._logs / f"{rec['id']}.err"
        try:
            size, mtime = out.stat().st_size, out.stat().st_mtime
        except OSError:
            size, mtime = 0, 0
        if size:
            at = datetime.fromtimestamp(mtime).astimezone().isoformat(timespec="seconds")
            parts.append(f"last {rec.get('agent') or 'run'} event {ev.last_event or 'unreadable'} at {at}")
        else:
            parts.append(f"the run wrote no event ({out.name} empty or missing)")
        try:
            tail = " ".join(err.read_text(errors="replace").splitlines()[-2:])[:200]
        except OSError:
            tail = ""
        if tail.strip():
            parts.append(f"stderr: {tail}")
        return "; ".join(parts)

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
        read = [self._store.frontmatter(m.read_text(errors="replace")) for m in msgs]
        senders = [meta.get("from") if meta.get("from") in TELL_SENDERS else "director" for meta, _ in read]
        header = _tell_header(senders)
        awaited = any(str(meta.get("awaited", "")).strip().lower() != "false" for meta, _ in read)   # no header: awaited (parity)
        named = len(_tell_kinds(senders)) > 1   # a mixed batch: each section names its sender
        parts = [header]
        for (meta, body), who in zip(read, senders):
            by = f" · {_TELL_WHO[who]}" if named else ""
            text = body.rstrip(chr(10))
            if who in _QUOTED:   # a supervisor's body never opens a section of its own (a forged « ## … · the Director »)
                text = "\n".join(f"> {l}" if l.strip() else ">" for l in text.splitlines())
            parts.append(f"\n## {meta.get('at', '').split(' ')[0]}{by}\n{text}\n")
        try:
            new = self.open(last["role"], "".join(parts), resume=last["id"], force=awaited)
        except SessionError as e:   # the messages stay queued
            raise SessionError(f"{e.reason}\nresume of {last['id']} failed: messages stay queued", 1, e.cause) from e
        sent = self._tell / key / "sent"
        for m in msgs:
            self._store.write(sent / m.name, m.read_bytes())
            m.unlink()
        return Told("resumed", key, new.id)


# ---------------------------------------------------------------- helpers

def _alive(pid: int) -> bool:
    """Whether a process lives (the default of Sessions' `alive`)."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OverflowError:
        return False
    return True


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
