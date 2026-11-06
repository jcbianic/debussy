"""heartbeat: the tick, every minute, in steps (bin/tick; ADR 0009 D25).

Bash first, zero tokens when idle: it runs a conversation turn when the Director wrote, lands the finished improve-<id>
branches, and wakes the governor's ops run only when agent mail waits. The pass is a sequence of steps; the service runs the
ones that are ported, in order, in ONE process (a Python start-up per pass, not per step), and tells the caller whether the
tick goes on or stops there (bin/tick's `exit 0` in the middle of a pass).

  Heartbeat.open(code_root, environ, ...)   the service on the real adapters of this tree (its GUILDERY_HOME the state)
  steps()                                   the names of the steps it runs, in the pass's order
  step(name)                                one step: True when it ends the pass
  run(names)                                the steps in that order, up to the first that ends the pass
  tick()                                    the whole pass: the lock, then every step (PASS), bin/tick's flow
  exports()                                 what the bash that follows needs: `pace`, `rc`, `quota_unknown`, `no_build`,
                                            as shell assignments

The steps, by group (a private module each): `_tick_messages` (reconcile 1, observe 1b, verify 1c, route 2, flush 2b),
`_tick_cards` (cards 3'': the orchestrated cards' sessions), `_tick_supervise` (supervise 3''': their classes, episodes and
incidents), `_tick_land` (land 2c, pr 2c, improve-queue 2c), `_tick_quota` (pause 3, build 3', quota 4), `_tick_turns` (spawn-queue 4, dispatch
4b). Each calls the services (Sessions, Talk, Converse, Ledger, PullRequests, Verifier, Notify), never a script that has one.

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
from guildery.service import (_tick_cards, _tick_chores, _tick_drive, _tick_gate, _tick_land, _tick_messages, _tick_quota, _tick_release,
                              _tick_supervise, _tick_turns)
from guildery.service._tick_pass import STOP, Pass, Ports

__all__ = ["Heartbeat", "STOP", "relaunch_stalled"]

_STEPS: dict[str, Callable] = {
    "reconcile": _tick_messages.reconcile, "observe": _tick_messages.observe, "verify": _tick_messages.verify,
    "route": _tick_messages.route, "flush": _tick_messages.flush,
    "land": _tick_land.land, "pr": _tick_land.pr, "improve-queue": _tick_land.improve_queue,
    "pause": _tick_quota.pause, "build": _tick_quota.build, "quota": _tick_quota.quota,
    "instance-prs": _tick_chores.instance_prs, "framing": _tick_chores.framing, "cards": _tick_cards.cards,
    "supervise": _tick_supervise.supervise, "release-merge": _tick_chores.release_merge, "publish": _tick_chores.publish,
    "spawn-queue": _tick_turns.spawn_queue, "dispatch": _tick_turns.dispatch, "follow": _tick_chores.follow,
    "sweep": _tick_chores.sweep, "disk": _tick_chores.disk, "brief": _tick_chores.brief,
    "release-steps": _tick_release.release_steps, "stacks": _tick_release.stacks, "drive": _tick_drive.drive,
    "dispatch-again": _tick_turns.dispatch_again, "gate": _tick_gate.gate,
}

# bin/tick's pass, in order. Each step may end it (the kill-switch, a hard stop, an idle pass...).
PASS = ("reconcile", "observe", "verify", "route", "flush", "land", "pr", "improve-queue", "pause", "build", "instance-prs", "framing", "cards", "supervise",
        "release-merge",
        "publish", "quota", "spawn-queue", "dispatch", "follow", "sweep", "disk", "brief", "release-steps", "stacks", "drive",
        "dispatch-again", "gate")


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

        def run(argv: list, extra: Mapping[str, str] | None = None, cwd: Path | None = None, timeout: float | None = None) -> "tuple[int, str]":
            try:
                r = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, errors="replace", env={**env, **(extra or {})}, cwd=cwd, timeout=timeout)
            except subprocess.TimeoutExpired:
                return 124, f"timed out after {timeout} s"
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

        def get_prs():
            if not prs:
                from guildery.service.pull_requests import PullRequests
                prs.append(PullRequests.open(code, env))
            return prs[0]

        def verify(task: str) -> int:
            from guildery.service.verification import Verifier

            def say(tag: str, text: str) -> None:
                p.logs.mkdir(parents=True, exist_ok=True)
                with open(p.logs / "verify.log", "a", encoding="utf-8") as f:
                    f.write((f"{p.iso()} [verify] {text}" if tag == "verify" else f"verify: refused: {text}") + "\n")
            return Verifier.open(code, env, say=say).work(task)

        def child(argv: list) -> "tuple[int, str, str]":
            try:
                r = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", env=env)
            except OSError as e:
                return 127, "", str(e)
            return r.returncode, r.stdout, r.stderr

        def sweep() -> int:
            def inherited(argv: list) -> int:
                return subprocess.run(argv, env=env).returncode
            return get_prs().chantiers(call=inherited, out=lambda t: (p.out.write(t + "\n"), p.out.flush()), err=p.append_log).sweep()

        def instance_prs():
            from guildery.service.instance_link import InstanceLink
            return InstanceLink.open(code, env).review_prs()

        def framing() -> list:
            from guildery.service.proposal_flow import ProposalFlow
            return relaunch_stalled(ProposalFlow.for_tree(home, store, settings, warn=lambda what, **f: warn(f"{what} {f}")))

        def cards_journal():
            from guildery.service.card_journal import CardJournal
            return CardJournal(home, store, settings, _git(home))

        def stacks():
            from guildery.service.stacks import Stacks
            return Stacks.open(code, env).refresh()

        def stack_listing() -> str:
            from guildery.service.stack_portal import Portal
            return Portal.open(code, env).listing()

        from guildery.repository.git import Git
        from guildery.repository.github import GhCli

        def wake(department: str, thread: str, session: str, text: str) -> str:
            as_session = Sessions.for_tree(code, {**env, "GUILDERY_SESSION_ID": session})
            return as_session.control.send(department, text, thread=thread, ppid=os.getppid(), pid=os.getpid())

        def drain(**kw) -> None:
            sessions.control.drain(**kw)

        ports = Ports(sessions=sessions, talk=talk, converse=converse, git=_git(home), run=run, background=background,
                      verify=verify, notify=notify.send, usage=lambda: ledger.usage(fetch=not dry), wake=wake, drain=drain,
                      github=GhCli(settings.get("INKLYNE_REPO"), ttl=0), inklyne=Git(settings.get("INKLYNE_DIR") or code, timeout=120),
                      instance_prs=instance_prs, framing=framing, cards=cards_journal(), merge=lambda pr: get_prs().merge(pr, into="release"), stacks=stacks,
                      stack_listing=stack_listing, sweep=sweep, child=child)
        from guildery.service.supervision import Supervision
        ports.supervision = Supervision(home, store, settings, ports.cards, sessions, clock=p.clock)
        from guildery.service.custody import Custody, slots_of
        ports.custody = Custody(home, store, clock=p.clock, slots=slots_of(settings))
        from guildery.service.identities import Identities
        ports.identities = Identities(sessions, store, settings, home=home, clock=p.clock, environ=env)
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

    def tick(self) -> int:
        """The whole pass (bin/tick): the lock runtime/tick.lock, then PASS's steps in order. A regular tick that finds the lock
        held is a no-op (it moves the spawn queue, a pass may last 6 to 19 min); a followup waits for it up to 300 s (the next turn
        must not wait for the next tick). A dry run takes no lock."""
        p, x = self._p, self._ports
        p.mkdir(p.logs, p.inbox / "processed", p.outbox / "sent", p.mailboxes / "governor" / "processed")
        if not p.dry:
            if not self._lock(300 if p.followup else 0):
                p.log("skip: previous tick still running")
                try:
                    x.drain(dry=False, usage_rc=lambda: x.usage().rc, spawn=lambda argv: x.run([str(p.bin / "guildery"), "spawn", *argv], None),
                            say=p.say)
                except Exception as e:
                    p.log(f"spawn-drain failed ({e})")
                return 0
            # The step clock is this pass's (one a killed pass left goes); its last step ends with the pass.
            (p.runtime / "tick.step").unlink(missing_ok=True)
        # The tick's start, once it holds the lock: the clock of the throttled steps (observe's PR pass, the drive).
        p.tick_at = int(time.time())
        p.mkdir(p.runtime / "drive")
        try:
            self.run(list(PASS))
        finally:
            if not p.dry:
                p.step_done()
        return 0

    def _lock(self, wait_s: int) -> bool:
        import fcntl
        self._p.runtime.mkdir(parents=True, exist_ok=True)
        self._lock_file = open(self._p.runtime / "tick.lock", "a")   # not inherited by the children (PEP 446); held to the end of the process
        deadline = time.time() + wait_s
        while True:
            try:
                fcntl.flock(self._lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return True
            except OSError:
                if time.time() >= deadline:
                    self._lock_file.close()
                    return False
                time.sleep(1)

    def exports(self) -> str:
        return self._p.shell_vars()


def relaunch_stalled(flow) -> list[str]:
    """Step 3'' framing: each idea of the board stalled at framing, re-sent fewer than FRAMING_AUTO_TRIES times, goes back to
    AIOps (ProposalFlow.advance, auto); each Go the maestro never started (`go_stall`: no session on it for GO_GRACE_S), nudged fewer
    than GO_AUTO_TRIES times, tells him again (a production-context card is refused while operating/NO_BUILD holds: it restarts by itself
    once the orchestra runs). Each restart is an incident.card event (by: tick). Returns the ids restarted."""
    from guildery.service.proposal_flow import FRAMING_AUTO_TRIES, GO_AUTO_TRIES, FlowRefused
    sent = []
    for card in flow.board():
        stall, go = card.get("framing_stall"), card.get("go_stall")
        if not ((stall and stall["tries"] < FRAMING_AUTO_TRIES) or (go and go["tries"] < GO_AUTO_TRIES)):
            continue
        try:
            flow.advance(card.id, auto=True)
        except FlowRefused:   # improvement paused, a session started since, or the orchestra stopped
            continue
        sent.append(card.id)
    return sent


def _git(home: Path):
    from guildery.repository.git import Git
    return Git(home, timeout=30)
