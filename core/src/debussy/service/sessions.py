"""sessions — the session module (ADR 0013): say something to a session, see how it does, list what runs, stop it.

Four agent-facing verbs on `Sessions`:

  tell(name, text, *, start=None, fresh=False, awaited=True) -> Told
      ONE act seen from different states. `name`: a name, a uuid, a unique prefix of 4+ characters, or a run id.
      - no such session: SessionError 1, unless `start` (a `Start`) gives the options of a new one, which starts;
      - an idle session: it RESUMES (the same Claude session when its transcript is there, else a fresh one carrying the last
        result), inheriting its cwd, model, context and items; `start` for it is SessionError 2 (« options apply at start
        only ») unless `fresh=True`: the old session is closed `superseded`, a new one opens under the name (4 while a run goes);
      - a run goes: the message is QUEUED in the ledger, read when that run ends, one batch per run (a cloud session's watch
        run is stopped instead and the message sent at once: its run may last hours);
      - a soft gate holds it (pace, gap, machine, pool, queue depth): outcome `held`, the message kept for the engine's pass;
      - a hard gate refuses (PAUSE, a disabled role, NO_BUILD, NO_IMPROVE, a closed session: cause CLOSED): SessionError 3,
        nothing written but an `events` row.
      Empty text: 2. The sender is derived from the caller (D9), never claimed: a supervisor's session never speaks as the
      Director (SessionError 3, cause `supervisor`).
  get(name, *, steps=0, wait_s=None) -> View
      a pure read (works on a `readonly` instance): the entry, its runs, the messages waiting, its result; `steps>0` the tail
      of the transcript (`agent.observe`); `wait_s`: a check of that session first (a run whose process died is settled), then
      polls until its latest run ends or the time is up. Unknown: 1.
  list(*, status, role, kind, requester, name, cwd, limit, **context) -> Listing
      a pure read: the sessions, newest first, each with its latest run, and the capacity (workers running, the cap, what
      waits, the machine).
  stop(name, *, reason="", drain=False) -> View
      the latest run signalled (`agent.kill`) and settled `stopped` (a run that already ended is never settled again); the
      session stays resumable. `reason` closes it too; `drain=True` closes it without killing anything: the messages it
      accepted are read first. A cloud session goes on on claude.ai/code until archived: its watcher only is stopped, the
      governor and `warn` get its URL.

`Sessions.for_tree(code_root, …)` builds it on the real adapters; the constructor takes them injected (tests: `FakeAgent`, an
in-memory `SqliteSessionStore`). The caller is declared once: `caller=`, else the environment's GUILDERY_RUN_ID or
GUILDERY_SESSION_ID resolved through the ledger, else unknown (the Director at his terminal); the engine passes
`engine("tick")`, the console `engine("console")`. What the verbs share with the engine's pass and the runner's reports is
`service/_session_core.Core`.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Mapping, Optional

from guildery.domain import limits
from debussy.domain import session_life
from debussy.domain import session_ledger as d
from guildery.domain.policy import Policy
from debussy.domain.session_gates import Capacity
from debussy.domain.session_ledger import Caller, Message, Run, SessionEntry
from debussy.repository.agent_cloud import ClaudeCloud
from debussy.repository.agent_runner import AgentRunner, ClaudeLocal
from guildery.repository.git import Git
from guildery.repository.github import GhCli
from guildery.repository.host import Host, for_platform
from debussy.repository.session_store import SqliteSessionStore
from guildery.repository.settings import Settings
from guildery.repository.state_store import PARIS, StateStore
from debussy.service._aftermath import run_shell
from debussy.service._session_core import CLOUD, DRAIN, Core, Places, SessionError, Told, caller_from, sender_of
from debussy.service.agent_ops import EFFORTS, Start
from guildery.service.ledger import Ledger

__all__ = ["EFFORTS", "Listing", "SessionError", "Sessions", "Start", "Told", "View"]

LIST_FILTERS = ("context", "board", "release", "dept", "thread", "backend")


@dataclass(frozen=True)
class View:
    """A session as `get` and `list` show it. `run`: its latest run (None for a held start); `runs`: all of them, oldest first
    (`get` only); `pending`: the messages no run has read yet (`get` only); `running`: its latest run goes; `result`: the latest
    run's answer once it ended; `steps`/`subagents`: the transcript's tail (`get(steps=…)`)."""
    entry: SessionEntry
    run: Optional[Run] = None
    runs: tuple = ()
    pending: tuple = ()
    running: bool = False
    result: str = ""
    steps: tuple = ()
    subagents: tuple = ()
    messages: tuple = ()   # every message of the session, pending and delivered, oldest first (`get` only)


@dataclass(frozen=True)
class Listing:
    sessions: tuple
    capacity: Capacity


def _prices(settings: Settings, lenient: bool) -> dict:
    """MODEL_PRICES (a JSON object in guildery.conf). Strict for a writer (a malformed table raises: the cost guards never go
    blind without a word); lenient for a reader ({}: its runs read unpriced)."""
    try:
        prices = json.loads(settings.get("MODEL_PRICES") or "{}")
    except ValueError:
        if not lenient:
            raise
        return {}
    return prices if isinstance(prices, dict) or not lenient else {}


class Sessions:
    """The sessions of one home. `ledger`: the SQLite ledger (`readonly`: a reader's, opened mode=ro); `state`/`settings`: the
    home's files and guildery.conf; `agent`/`cloud`: the AgentRunner adapters (local, Claude Code's cloud); `spend`: what reads
    the quota (service.ledger.Ledger); `clock`: an aware datetime; `sleep`: what `get(wait_s=…)` pauses with; `host`: the
    machine's load (None: not read); `github`: the review's reads; `git(cwd)`: a checkout; `shell(argv)`: a command of the
    Guildery; `environ`: where the caller is read from when `caller` is not given; `warn`: the caller's stderr."""

    def __init__(self, ledger: SqliteSessionStore, state: StateStore, settings: Settings, agent: AgentRunner, *,
                 cloud: Optional[AgentRunner] = None, spend=None, home: Path | str, code: Path | str | None = None,
                 policy: Optional[Policy] = None, clock: Optional[Callable[[], datetime]] = None,
                 sleep: Callable[[float], None] = time.sleep, host: Optional[Host] = None, github=None,
                 git: Callable = Git, shell: Callable = run_shell, environ: Optional[Mapping[str, str]] = None,
                 warn: Callable[[str], None] = lambda text: None, caller: Optional[Caller] = None, readonly: bool = False):
        home = Path(home)
        self._ledger, self._clock, self._sleep, self._readonly = ledger, clock or (lambda: datetime.now(PARIS)), sleep, readonly
        self._environ = dict(environ or {})
        self._caller = caller if caller is not None else caller_from(ledger, self._environ)
        self._core = Core(ledger, state, settings, Places.of(settings, home, Path(code) if code else home), local=agent,
                          cloud=cloud, spend=spend, caller=self._caller, clock=self._clock, sleep=sleep, host=host,
                          github=github, git=git, shell=shell, policy=policy, warn=warn)

    @classmethod
    def for_tree(cls, code_root: Path | str, environ: Optional[Mapping[str, str]] = None, *, readonly: bool = False,
                 caller: Optional[Caller] = None, warn: Callable[[str], None] = lambda text: None) -> "Sessions":
        """On the real adapters: guildery.conf of the tree `code_root` (its GUILDERY_HOME the state), the ledger at SESSIONS_DB
        or `<state>/memory/log/sessions.sqlite`, `claude` and `gh` of the PATH, git, this machine. The runs report back to
        `<code_root>/bin/lib/session-runs`. `readonly`: a reader's (the ledger mode=ro, no runner reports, no host read, a
        malformed MODEL_PRICES leaves its runs unpriced)."""
        env = dict(os.environ if environ is None else environ)
        code_root = Path(code_root)
        settings = Settings.load(code_root, env)
        home = Path(settings.get("GUILDERY_HOME") or code_root)
        state = StateStore(home)
        runtime = Path(settings.get("RUNTIME") or home / "runtime")
        logs = Path(settings.get("LOGS") or runtime / "logs")
        ledger = SqliteSessionStore(settings.get("SESSIONS_DB") or home / d.SESSIONS_DB, readonly=readonly)
        control = None if readonly else [str(code_root / "bin/lib/session-runs")]
        omp = env.get("PI_CODING_AGENT_DIR") or str(Path(env.get("HOME", "~")).expanduser() / ".omp/agent")
        local = ClaudeLocal(logs, settings.get("CLAUDE_DIR") or Path("~/.claude").expanduser(), _prices(settings, lenient=readonly),
                            omp_dir=omp, control=control)
        repo = settings.get("PRODUCT_REPO")
        github = GhCli(repo, ttl=0)
        cloud = ClaudeCloud(logs, github, repo, control=control, poll_s=settings.number("CLOUD_POLL_S", 120),
                            timeout_s=settings.number("CLOUD_TIMEOUT_S", 21600))
        return cls(ledger, state, settings, local, cloud=cloud, spend=Ledger(state, settings, home=home, git=Git(home, timeout=10)),
                   home=home, code=code_root, host=None if readonly else for_platform(home), github=github, environ=env,
                   warn=warn, caller=caller, readonly=readonly)

    @property
    def caller(self) -> Caller:
        return self._caller

    # ------------------------------------------------------------------ tell

    def tell(self, name: str, text: str, *, start: Optional[Start] = None, fresh: bool = False, awaited: bool = True,
             force: bool = False, force_unknown: bool = False) -> Told:
        self._writable()
        if not text.strip():
            raise SessionError("empty message", 2)
        sender = self._sender()
        core = self._core
        entry = core.resolve(name)
        if entry is not None and entry.closed and start is not None and name == entry.name:
            entry = None   # a closed session's name is free again: the options start a new one
        if entry is None:
            if start is None:
                raise SessionError(f"no session {name}: give the start options (a role) to start one", 1)
            return self._start(name, text, start, sender, awaited, force=force, force_unknown=force_unknown)
        if entry.closed:
            core.refused("tell", entry.id, "CLOSED", "closed")
            raise SessionError(f"refusing to tell {entry.name or entry.id[:8]}: session fermée "
                               f"({entry.closed_reason or 'closed'}, {entry.closed_at}); don't retry", 3, "CLOSED")
        latest = core.latest(entry.id)
        if fresh:
            if core.going(latest):
                raise SessionError(f"session {entry.name or entry.id[:8]} is running (run {latest.id[:8]}): tell it, or stop it first", 4)
            if not entry.name:
                raise SessionError("fresh: only a named session can be opened again under its name", 2)
            return self._start(entry.name, text, start or _start_of(entry), sender, awaited, supersede=entry.id,
                               force=force, force_unknown=force_unknown)
        if start is not None:
            raise SessionError(f"session {entry.name or entry.id[:8]} exists: options apply at start only (fresh=True to open a new one)", 2)
        message = Message(entry.id, self._now(), sender, text, awaited)
        if core.going(latest) and entry.backend == CLOUD:
            core.stop_run(latest.id, "a message was sent into the cloud session: the next run watches it")
        elif core.going(latest):
            return core.queue(entry, text, sender, awaited=awaited)
        return core.deliver(entry.id, message=message, force=awaited or force, queued=False, force_unknown=force_unknown)

    def _start(self, name: str, text: str, start: Start, sender: str, awaited: bool, supersede: str = "", *,
               force: bool = False, force_unknown: bool = False) -> Told:
        try:
            session_life.parse_name(name)
        except ValueError as e:
            raise SessionError(str(e), 2) from e
        entry, prefix, suffix = self._core.draft(name, start, self._caller)
        return self._core.open(entry, prefix + text.rstrip("\n") + suffix, sender, awaited=awaited, force=start.force or force,
                               force_unknown=start.force_unknown or force_unknown, supersede=supersede)

    def _sender(self) -> str:
        """The derived sender; a supervisor's session (the environment's run or session naming one in the ledger) never speaks
        as the Director, whatever caller was declared."""
        sender = sender_of(self._caller)
        if sender == "director":
            env = caller_from(self._ledger, self._environ)
            if limits.is_supervisor(env.role):
                raise SessionError(f"refusing to tell as the Director: {env.role} is a supervisor, its word is never the Director's",
                                   3, "supervisor")
        return sender

    # ------------------------------------------------------------------ get

    def get(self, name: str, *, steps: int = 0, wait_s: Optional[float] = None, poll_s: float = 1.0) -> View:
        core = self._core
        entry = self._entry(name)
        if wait_s is not None:
            deadline = self._clock().timestamp() + wait_s
            while True:
                latest = core.latest(entry.id)
                if latest is not None and core.going(latest) and not self._readonly:
                    latest = core.check(latest.id)
                if not core.going(latest) or self._clock().timestamp() >= deadline:
                    break
                self._sleep(poll_s)
            entry = self._entry(entry.id)
        runs = tuple(core.runs(entry.id))
        latest = runs[-1] if runs else None
        ev = core.observe(entry, latest, steps) if latest is not None and steps > 0 else None
        return View(entry, latest, runs, tuple(core.pending(entry.id)), core.going(latest),
                    "" if latest is None or core.going(latest) else latest.result,
                    tuple(ev.steps) if ev else (), tuple(ev.subagents) if ev else (), tuple(core.messages(entry.id)))

    # ------------------------------------------------------------------ list

    def list(self, *, status: str = "", role: str = "", kind: str = "", requester: str = "", name: str = "", cwd: str = "",
             limit: int = 0, **context: str) -> Listing:
        bad = [k for k in context if k not in LIST_FILTERS]
        if bad:
            raise SessionError(f"filter: one of {'|'.join(LIST_FILTERS)}, not {bad[0]}", 2)
        equals = {k: v for k, v in (("status", status), ("role", role), ("kind", kind), ("requester_session", requester),
                                    ("name", name), ("cwd", cwd), *context.items()) if v}
        core = self._core
        out = []
        for entry in self._ledger.sessions(limit=limit, **equals):
            latest = core.latest(entry.id)
            out.append(View(entry, latest, running=core.going(latest),
                            result="" if latest is None or core.going(latest) else latest.result))
        return Listing(tuple(out), core.capacity())

    # ------------------------------------------------------------------ stop

    def stop(self, name: str, *, reason: str = "", drain: bool = False) -> View:
        self._writable()
        core = self._core
        entry = self._entry(name)
        latest = core.latest(entry.id)
        if drain:
            entry = core.close(entry.id, reason or "drained", DRAIN)
            if not core.going(latest) and core.pending(entry.id):
                try:
                    core.deliver(entry.id, draining=True)
                except SessionError:
                    pass   # the messages stay: the pass reads them
            return self.get(entry.id)
        if core.going(latest):
            core.stop_run(latest.id, "stopped" + (f": {reason}" if reason else ""))
            core.notice(core.resolve(entry.id), "arrêtée par stop")
        if reason:
            core.close(entry.id, reason)
        return self.get(entry.id)

    # ------------------------------------------------------------------ internal

    def _writable(self) -> None:
        if self._readonly:
            raise SessionError("a reader's instance (readonly): it writes nothing", 2)

    def _entry(self, name: str) -> SessionEntry:
        entry = self._core.resolve(name)
        if entry is None:
            raise SessionError(f"no session {name}", 1)
        return entry

    def _now(self) -> str:
        return self._clock().isoformat(timespec="seconds")


def _start_of(entry: SessionEntry) -> Start:
    """The options a session was started with, as far as its entry keeps them (a `fresh` start without new options)."""
    return Start(role=entry.role, cwd=entry.cwd, model=entry.model_role, effort=entry.effort, budget=entry.budget_usd,
                 alert_usd=entry.alert_usd, tools=None if entry.tools is None else ",".join(entry.tools), thread=entry.thread,
                 items=entry.items, release=entry.release, dept=entry.dept, context=entry.context, board=entry.board,
                 cloud=entry.backend == CLOUD, permissions=entry.permissions or None)

