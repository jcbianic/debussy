"""switches: the flag files, read and written in one place.

A switch is a flag file (domain/limits.FLAG_FILES: PAUSE, HARDSTOP, NO_BUILD, NO_IMPROVE, REMOTE_HOLD; and NO_VERIFY, which
the verify worker reads alone). Every caller used to redo the existence test, the guildery.conf path override (PAUSE_FILE,
HARDSTOP_FILE), the motif (the file's first non-empty line) and the refusal text. They ask here instead:

  on(flag) -> bool                 the file exists
  held(flag) -> Held | None        None when absent; else the motif and the file's mtime
  refusal(flag) -> str             the line a caller logs or answers while the flag holds, "" when it does not
  path(flag) -> Path               where the flag lives (the override applied), for the one who writes or reads it whole
  flags() -> {name: motif}         every flag present: the `flags` of a limits.Snapshot

and the Director's console turns them (the rules are domain/switches.py):

  turn(name, on)                   cut (the flag says who and when) or restore (the flag goes) a switch or a line, with what the
                                   gesture means: « Reprendre » lifts the quota's hard stop and wakes the tick, the Répétitions
                                   back start a worker; a gesture already made raises `Already`, writing nothing
  wake(drive=True)                 start the tick now; with `drive`, first ask the governor to put work in flight (`Halted`
                                   while the Guildery is paused or at the quota's hard stop: it would have no effect)

A switch is the Director's: `turn` raises `Forbidden` when the caller is a supervisor's session. supervisor_caller(home, environ)
says who that is: the role of the record runtime/sessions/<GUILDERY_SESSION_ID>.json when it is a supervisor's (tm-*,
boardmaster, dispatch-*: domain/limits.is_supervisor), the caller's id or any ancestor process's (/proc), else "". A cheap guard,
not a sandbox: a supervisor has Bash.

The refusal text is domain/limits.flag_refusal's: one rule, not a copy. Files are read from the disk of `home` (a temporary folder
is the fake in a test); the tick is woken through a `Host` (a FakeHost in a test), `kick_verify` starts the verify worker (a
recorder in a test), `clock` is an aware datetime. Only the console's writes need them: a reader builds `Switches(home)` alone.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterable, Mapping, Optional

from guildery.domain import limits
from guildery.domain import switches as rules
from guildery.domain.moment import PARIS
from guildery.repository.host import Host, for_platform
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore

TICK = "guildery-tick.service"

_OVERRIDES = {"PAUSE": "PAUSE_FILE", "HARDSTOP": "HARDSTOP_FILE"}   # guildery.conf keys that move a flag file
_SESSION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,159}")


def supervisor_caller(home: Path | str, environ: Mapping[str, str] | None, settings=None, *,
                      ancestors: Callable[[], Iterable[str]] | None = None) -> str:
    """The supervisor whose session calls (GUILDERY_SESSION_ID naming a record of runtime/sessions/, guildery.conf's SESSIONS or
    RUNTIME when `settings` moves it, whose role is a tm-*, boardmaster or dispatch-*), else "". The id is the caller's
    `environ`'s, then every ancestor process's (`ancestors()`, default this process's from /proc, none without it): a supervisor's
    Bash that unsets or forges the variable still runs under its claude process, which carries the real one.

    It identifies the CALLING SESSION; it is NOT a security boundary against a hostile supervisor, which runs as the same unix
    user as the Guildery and can rewrite its own session record's role, detach a process (setsid, a double fork) so the
    ancestor walk finds nothing, or write the state files directly. The guard keeps an honest supervisor to its verbs and caps;
    the real isolation would be a separate unix user for the supervisors (a follow-up, not done)."""
    return next((r for r in _caller_roles(home, environ, settings, ancestors) if limits.is_supervisor(r)), "")


def caller_role(home: Path | str, environ: Mapping[str, str] | None, settings=None, *,
                ancestors: Callable[[], Iterable[str]] | None = None) -> str:
    """Who signs a gesture made through a script: the supervisor that calls (supervisor_caller), else the role of the first
    session of the caller's `environ`, then of its ancestors, that has a record; « manual » when the caller names a session
    with no record, « director » when it names none (a terminal of his)."""
    roles = list(_caller_roles(home, environ, settings, ancestors))
    sup = next((r for r in roles if limits.is_supervisor(r)), "")
    if sup or roles:
        return sup or roles[0]
    return "manual" if (environ or {}).get("GUILDERY_SESSION_ID") else "director"


def _caller_roles(home, environ, settings, ancestors):
    """The roles of the caller's session and of its ancestors' that have a record, nearest first."""
    get = settings.get if settings is not None else (lambda key: None)
    folder = Path(get("SESSIONS") or Path(get("RUNTIME") or Path(home) / "runtime") / "sessions")
    own = (environ or {}).get("GUILDERY_SESSION_ID") or ""
    walk = ancestors if ancestors is not None else (lambda: ancestor_session_ids(os.getppid()))
    seen = set()
    for sid in (own, *walk()):
        if sid in seen or not _SESSION_ID.fullmatch(sid or ""):
            continue
        seen.add(sid)
        try:
            rec = json.loads((folder / f"{sid}.json").read_text())
        except (OSError, ValueError):
            continue
        role = rec.get("role") if isinstance(rec, dict) else None
        if isinstance(role, str) and role:
            yield role


def ancestor_session_ids(pid: int, proc: Path = Path("/proc"), depth: int = 64):
    """The GUILDERY_SESSION_ID of `pid` and of its ancestors, nearest first, read from `proc` (/proc/<pid>/environ and
    status); nothing where it is not (macOS) or unreadable, `depth` processes at most."""
    seen: set[int] = set()
    while pid > 1 and pid not in seen and len(seen) < depth:
        seen.add(pid)
        try:
            env = (proc / str(pid) / "environ").read_bytes().split(b"\0")
            status = (proc / str(pid) / "status").read_text()
        except OSError:
            return
        for kv in env:
            if kv.startswith(b"GUILDERY_SESSION_ID=") and len(kv) > 20:
                yield kv[20:].decode(errors="replace")
                break
        pid = next((int(l.split()[1]) for l in status.splitlines() if l.startswith("PPid:") and l.split()[1:2] and l.split()[1].isdigit()), 0)


def tree_settings(code_root: Path | str, environ: Mapping[str, str] | None):
    """The guildery.conf of the tree `code_root` read with `environ` (GUILDERY_STATE_DIR on an instance moves the records), for
    supervisor_caller and caller_role from a script; None when the instance is unreadable (`code_root`'s runtime/sessions/)."""
    try:
        return Settings.load(code_root, environ)
    except ValueError:
        return None


# The raw session verbs a supervisor never calls (3): they would skip `supervise stop`'s and the wake's caps and guards, mail an
# agent, settle the records or turn a switch. Not in Sessions.open: a supervisor's `nudge` resumes a card's run through tell ->
# open from inside its session. `ps`, `logs` (read-only) and `tell` (Sessions.tell guards its sender) stay open.
NOT_A_SUPERVISOR_S = ("spawn", "stop", "archived", "send", "reconcile", "improve-where")
# The runner's internal verbs: a supervisor's own runner calls them on its own run (`own_run`: the process tree says so, not
# GUILDERY_SESSION_ID; review 2 Q3, review 3 S2.1); on any other run they would kill a card's claude (`_reap`) or settle its
# record and free its slot (`_finish`).
OWN_RUN_ONLY = ("_watch", "_finish", "_reap", "_cloudwatch")


def supervisor_refusal(verb: str, named: list, code_root: Path | str, environ: Mapping[str, str] | None, *, command: str = "",
                       guarded: Iterable[str] = NOT_A_SUPERVISOR_S,
                       ancestors: Callable[[], Iterable[str]] | None = None) -> str:
    """The line a CLI answers (exit 3) when a supervisor's session calls `verb`, "" when it may go on. `guarded` are the verbs
    no supervisor calls (a CLI lists its own; default NOT_A_SUPERVISOR_S), plus OWN_RUN_ONLY, which a supervisor's runner may
    call on its own run (`own_run`, told by `named`, the arguments after the verb). `command` is how the refusal names the verb
    (default the verb itself): « refusing to <command>: <role> is a supervisor, its acts go through `bin/guildery supervise` »."""
    if verb not in guarded and verb not in OWN_RUN_ONLY:
        return ""
    env = dict(os.environ if environ is None else environ)
    settings = tree_settings(code_root, env)
    who = supervisor_caller(code_root, env, settings, ancestors=ancestors)
    if who and verb in OWN_RUN_ONLY and own_run(verb, named[:1], Path(code_root), env, settings):
        who = ""
    if not who:
        return ""
    return f"refusing to {command or verb}: {who} is a supervisor, its acts go through `bin/guildery supervise` (its caps and guards)"


def own_run(verb: str, named: list, code_root: Path, env: Mapping[str, str], settings) -> bool:
    """Whether a supervisor's internal verb names its own run (review 3, S2.1), told by the process tree, not by the
    environment the caller may forge: the run's runner (its record's pid) is this process's parent (`_watch` and `_finish`,
    which the runner starts) or this process (`_cloudwatch`, detached as the run's watcher). A cloud watcher starts before
    its record has a pid: until then the id of its environment names it."""
    rid = named[0] if named else ""
    if not _SESSION_ID.fullmatch(rid):
        return False
    get = settings.get if settings is not None else (lambda key: None)
    folder = Path(get("SESSIONS") or Path(get("RUNTIME") or code_root / "runtime") / "sessions")
    try:
        rec = json.loads((folder / f"{rid}.json").read_text())
    except (OSError, ValueError):
        return False
    pid = rec.get("pid") if isinstance(rec, dict) else None
    if verb == "_cloudwatch":
        return pid == os.getpid() or (pid is None and env.get("GUILDERY_SESSION_ID") == rid)
    return isinstance(pid, int) and pid > 1 and pid == os.getppid()


@dataclass(frozen=True)
class Held:
    """A flag that holds: `motif` is the file's first non-empty line ("" when empty), `since` its mtime (epoch s)."""
    motif: str
    since: float


class Already(RuntimeError):
    """`turn`: the switch is already as asked, nothing was written. The message is the sentence for the Director."""


class Halted(RuntimeError):
    """`wake`: the Guildery is paused or at the quota's hard stop, a drive would have no effect. The message is the sentence."""


class Forbidden(RuntimeError):
    """`turn`: the caller is a supervisor's session; a switch is the Director's. Nothing was written."""


class Switches:
    def __init__(self, home: Path | str, settings=None, runtime: Path | str | None = None, *, host: Host | None = None,
                 kick_verify: Callable[[], None] | None = None, clock: Callable[[], datetime] | None = None,
                 environ: Mapping[str, str] | None = None):
        """`environ`: the caller's environment, for `turn`'s guard (default: this process's)."""
        self._home = Path(home)
        self._environ = environ
        self._settings = settings
        self._runtime = Path(runtime) if runtime is not None else None
        self._clock = clock or (lambda: datetime.now(PARIS))
        self._store = StateStore(self._home, self._clock)
        self._host, self._kick = host, kick_verify or self._kick_worker

    def _tick_host(self) -> Host:
        if self._host is None:
            self._host = for_platform(self._home)   # the machine's (systemd or launchd), built when first needed
        return self._host

    def path(self, flag: str) -> Path:
        key = _OVERRIDES.get(flag)
        over = self._settings.get(key) if key and self._settings is not None else None
        if over:
            return Path(over)
        if flag == "HARDSTOP" and self._runtime is not None:
            return self._runtime / "quota.hardstop"
        return self._home / (limits.FLAG_FILES.get(flag) or rules.EXTRA_FILES[flag])

    def on(self, flag: str) -> bool:
        return self.path(flag).exists()

    def held(self, flag: str) -> Optional[Held]:
        p = self.path(flag)
        try:
            since = p.stat().st_mtime
        except OSError:
            return None
        try:
            motif = _first_line(p.read_text(errors="replace"))
        except OSError:
            motif = ""
        return Held(motif, since)

    def refusal(self, flag: str) -> str:
        h = self.held(flag)
        return limits.flag_refusal(flag, h.motif).reason if h is not None else ""

    def flags(self) -> dict[str, str]:
        out = {}
        for name in limits.FLAG_FILES:
            h = self.held(name)
            if h is not None:
                out[name] = h.motif
        return out

    def turn(self, name: str, on: bool) -> None:
        """`name`: a console switch (domain/switches.SWITCHES) or line (LINES). Off: the flag is written (who, from where, when);
        on: it goes. `Already` (nothing written) when it is as asked; OSError when the disk refuses."""
        flag = rules.FLAG_OF.get(name)
        if flag is None:
            raise ValueError(f"unknown switch: {name}")
        who = supervisor_caller(self._home, os.environ if self._environ is None else self._environ, self._settings)
        if who:
            raise Forbidden(f"{who} : un superviseur ne touche pas aux interrupteurs, ils sont au Directeur")
        t = rules.transition(name, on, running=not self.on(flag), hardstop=self.on("HARDSTOP"))
        if t.already:
            raise Already(t.already)
        if on:
            self.path(flag).unlink(missing_ok=True)
        else:
            self._store.write(self.path(flag), rules.off_line(name, self._clock()))
        if t.lift_hardstop:
            self.path("HARDSTOP").unlink(missing_ok=True)   # « Reprendre » lifts the quota's hard stop too (bin/tick laid it)
        if t.wake_tick:
            self.wake(drive=False)
        if t.kick_verify:
            self._kick()

    def wake(self, drive: bool = True) -> None:
        """The tick now, by its service, without waiting (the Host never raises). `drive`: the governor first gets the mail the
        tick itself writes every DRIVE_EVERY_MIN, asking for work in flight; `Halted` (nothing written) while paused or at the hard stop."""
        if drive:
            why = rules.halt_reason(pause=self.on("PAUSE"), hardstop=self.on("HARDSTOP"))
            if why:
                raise Halted(rules.halted_text(why))
            self._store.post("governor", "drive", rules.DRIVE_ASK, "drive")
        self._tick_host().start(TICK)

    def _kick_worker(self) -> None:
        """`bin/verify kick`, detached, when the Répétitions come back: the worker in a service of its own, with the Guildery's
        environment; one already alive: nothing starts. A launch that fails is no error of the write (the next tick kicks again)."""
        try:
            log = self._home / "runtime/logs/verify.log"
            log.parent.mkdir(parents=True, exist_ok=True)
            with open(log, "a") as out:
                subprocess.Popen([str(self._home / "bin/verify"), "kick"], stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True)
        except OSError:
            pass


def _first_line(text: str) -> str:
    return next((l.strip() for l in text.splitlines() if l.strip()), "")
