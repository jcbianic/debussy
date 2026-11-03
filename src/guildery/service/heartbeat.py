"""heartbeat: the tick, every minute, in steps (bin/tick; ADR 0009 D25).

Bash first, zero tokens when idle: it runs a conversation turn when the Director wrote, lands the finished improve-<id>
branches, and wakes the governor's ops run only when agent mail waits. The pass is a sequence of steps; the service runs the
ones that are ported, in order, in ONE process (a Python start-up per pass, not per step), and tells the caller whether the
tick goes on or stops there (bin/tick's `exit 0` in the middle of a pass).

  Heartbeat.open(code_root, environ, ...)   the service on the real adapters of this tree (its GUILDERY_HOME the state)
  steps()                                   the names of the steps it runs, in the pass's order
  step(name)                                one step: True when it ends the pass
  run(names)                                the steps in that order, up to the first that ends the pass
  exports()                                 what the bash that follows needs: `pace`, `rc`, `quota_unknown`, `no_build`,
                                            as shell assignments

The steps, by group (a private module each): `_tick_messages` (reconcile 1, observe 1b, verify 1c, route 2, flush 2b),
`_tick_land` (land 2c, improve-queue 2c), `_tick_quota` (pause 3, build 3', quota 4), `_tick_turns` (spawn-queue 4, dispatch
4b). Each calls the services (Sessions, Talk, Converse, Ledger, PullRequests, Notify), never a script that has one.

A step that fails never stops the tick: the exception is one tick.log line, and the next step runs. Under `dry` (the tick's
--dry-run: bin/tick's header) nothing is written, no child that acts runs, no gh, curl or fetch; the output is one line per step
(its id, the guard as evaluated), then the acts and log lines it would write, indented, no timestamps.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, Mapping, TextIO

from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service import _tick_land, _tick_messages, _tick_quota, _tick_turns
from guildery.service._tick_pass import STOP, Pass, Ports

__all__ = ["Heartbeat", "STOP"]

_STEPS: dict[str, Callable] = {
    "reconcile": _tick_messages.reconcile, "observe": _tick_messages.observe, "verify": _tick_messages.verify,
    "route": _tick_messages.route, "flush": _tick_messages.flush,
    "land": _tick_land.land, "improve-queue": _tick_land.improve_queue,
    "pause": _tick_quota.pause, "build": _tick_quota.build, "quota": _tick_quota.quota,
    "spawn-queue": _tick_turns.spawn_queue, "dispatch": _tick_turns.dispatch, "dispatch-again": _tick_turns.dispatch_again,
}


class Heartbeat:
    def __init__(self, p: Pass, ports: Ports):
        self._p, self._ports = p, ports

    @classmethod
    def open(cls, code_root: Path | str, environ: Mapping[str, str] | None = None, *, bin_dir: Path | str | None = None,
             tick_at: int | None = None, followup: bool = False, dry: bool = False, out: TextIO | None = None) -> "Heartbeat":
        """The service on the real adapters. `code_root`: the tree (guildery.conf, bin/); `bin_dir`: where the scripts the
        steps start are (the tree's bin/ by default); `tick_at`: the pass's start (epoch seconds, now by default)."""
        from guildery.service.converse import Converse, Spawned
        from guildery.service.ledger import Ledger
        from guildery.service.notify import Notify
        from guildery.service.sessions import Sessions
        from guildery.service.talk import Talk
        code = Path(code_root)
        env = dict(os.environ if environ is None else environ)
        settings = Settings.load(code, env)
        home = Path(settings.get("GUILDERY_HOME") or code)
        store = StateStore(home)
        bins = Path(bin_dir) if bin_dir else code / "bin"
        p = Pass(home=home, code=code, bin_dir=bins, settings=settings, store=store, out=out or sys.stdout,
                 tick_at=int(time.time()) if tick_at is None else tick_at, dry=dry, followup=followup)
        warn = p.append_log

        def run(argv: list, extra: Mapping[str, str] | None = None) -> "tuple[int, str]":
            try:
                r = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, errors="replace", env={**env, **(extra or {})})
            except OSError as e:
                return 127, str(e)
            return r.returncode, r.stdout

        def background(argv: list, log: Path) -> None:
            log.parent.mkdir(parents=True, exist_ok=True)
            with open(log, "a") as f:
                subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=f, env=env)

        sessions = Sessions.for_tree(code, env, warn=warn)
        notify = Notify.open(code, env)
        discord, push = notify.channels()
        talk = Talk(store, settings, sessions, discord, home=home, push=push)

        def spawn(args: list):
            try:
                r = subprocess.run([str(bins / "guildery"), *args], capture_output=True, text=True, errors="replace",
                                   stdin=subprocess.DEVNULL, env=env)
            except OSError as e:
                return Spawned(127, "", str(e))
            return Spawned(r.returncode, r.stdout, r.stderr)

        converse = Converse(talk, store, settings, sessions, spawn, home=home, say=lambda line: warn(line))
        ledger = Ledger.for_tree(code, env)
        prs: list = []

        def verify(task: str) -> int:
            if not prs:
                from guildery.service.pull_requests import PullRequests

                def say(tag: str, text: str) -> None:
                    p.logs.mkdir(parents=True, exist_ok=True)
                    with open(p.logs / "verify.log", "a", encoding="utf-8") as f:
                        f.write((f"{p.iso()} [verify] {text}" if tag == "verify" else f"verify: refused: {text}") + "\n")
                prs.append(PullRequests.open(code, env, say=say))
            return prs[0].work(task)

        def wake(department: str, thread: str, session: str, text: str) -> str:
            as_session = Sessions.for_tree(code, {**env, "GUILDERY_SESSION_ID": session})
            return as_session.control.send(department, text, thread=thread, ppid=os.getppid(), pid=os.getpid())

        def drain(**kw) -> None:
            sessions.control.drain(**kw)

        ports = Ports(sessions=sessions, talk=talk, converse=converse, git=_git(home), run=run, background=background,
                      verify=verify, notify=notify.send, usage=lambda: ledger.usage(fetch=not dry), wake=wake, drain=drain)
        return cls(p, ports)

    def steps(self) -> tuple[str, ...]:
        return tuple(_STEPS)

    def step(self, name: str) -> bool:
        """Run one step: True when it ends the pass (the kill-switch, a hard stop...)."""
        if name not in _STEPS:
            raise KeyError(f"no such step: {name}")
        try:
            return bool(_STEPS[name](self._p, self._ports))
        except Exception as e:   # a step that fails never stops the tick
            self._p.log(f"{name} step failed: {type(e).__name__}: {e}")
            return False

    def run(self, names: list[str]) -> bool:
        """The steps in that order; True when one ended the pass (the later ones did not run)."""
        return any(self.step(name) for name in names)

    def exports(self) -> str:
        return self._p.shell_vars()


def _git(home: Path):
    from guildery.repository.git import Git
    return Git(home, timeout=30)
