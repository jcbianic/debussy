"""session_tick — the engine's pass over the session ledger (ADR 0013 D7). Not agent-facing: the heartbeat calls it once a pass.

  Tick.for_tree(code_root, environ=None, *, sessions=None, warn=…)   on the real adapters (or over a `Sessions` already built)
  sweep() -> list[Change]
      ONE idempotent pass, safe to run concurrently (two processes on one ledger file: each write is a `BEGIN IMMEDIATE`
      transaction of the session core that checks the run's state again inside it, so a run is settled once and a message
      read by one run). In order:
        1. every run that goes is looked at (`Core.check`): its process died, it is settled (an exit code: done|failed) or
           `lost` (none: its cause, `_lost_cause`); alive, its budget alert fires once (what bin/guildery `_watch` polled every
           10 s) and its transcript is learnt. A `starting` run younger than START_GRACE_S is left alone (its launch may be
           under way in another process). A run that goes for a session closed without drain is stopped (a race with stop).
        2. the messages waiting for an idle session (open, or closed with drain) are read by one new run (`Core.deliver`).
        3. the held starts, oldest first (`Core.start_held`): started when the gates allow it, else left held as they were.
        4. the close rules: a one-shot session (`session_life.ephemeral`) whose run ended and that has nothing waiting is
           closed `one-shot` (the end of a run does it too; this catches a launch that failed or a report that never came).
      Nothing due: nothing happens and the list is empty. A gate that holds again writes no change (the core may add an
      `events` row of the hold). Under true concurrency, both passes may report the same change: the ledger has it once.

`Change` says what happened; the log line is the caller's. Replaces `Sessions.reconcile`, `Control.drain`, `Control.deliver`,
`Identities.tend` and `bin/spawn-drain`.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Mapping, Optional

from guildery.domain import session_life
from guildery.domain.session_ledger import Run, SessionEntry, engine
from guildery.repository.session_store import SqliteSessionStore
from guildery.repository.state_store import PARIS
from guildery.service._session_core import DRAIN, GOING, Core, SessionError

__all__ = ["Change", "Tick"]

START_GRACE_S = 300     # a `starting` run older than this has no launch under way: its launcher died
RECENT_CLOSED = 200     # how many of the latest closed sessions are read for a drain still to finish


@dataclass(frozen=True)
class Change:
    """One thing the pass did. `what`: `settled` (a run ended: `outcome` done|failed|lost, `detail` the cause of a lost one),
    `alerted` (a running run passed its alert), `stopped` (a run of a closed session), `delivered` (waiting messages read by a
    new run: `outcome` started|resumed), `started` (a held start began), `failed` (a launch failed: `detail` why), `closed`
    (`outcome` the reason). `session` the uuid, `name` its name, `run` the run concerned."""
    what: str
    session: str
    name: str = ""
    run: str = ""
    outcome: str = ""
    detail: str = ""


class Tick:
    """The pass over one ledger. `core`: the session core (`service/_session_core.Core`) the verbs share; `ledger`: the store
    it writes (the same file); `clock`: an aware datetime (the grace of a starting run); `warn`: a line for what failed."""

    def __init__(self, core: Core, ledger: SqliteSessionStore, *, clock: Optional[Callable[[], datetime]] = None,
                 warn: Callable[[str], None] = lambda text: None):
        self._core, self._db = core, ledger
        self._clock, self._warn = clock or (lambda: datetime.now(PARIS)), warn

    @classmethod
    def for_tree(cls, code_root: Path | str, environ: Optional[Mapping[str, str]] = None, *, sessions=None,
                 warn: Callable[[str], None] = lambda text: print(text, file=sys.stderr)) -> "Tick":
        """On the real adapters of the tree `code_root` (the caller `engine("tick")`), or over `sessions` (a writer's
        `Sessions`, its core and ledger shared)."""
        if sessions is None:
            from guildery.service.sessions import Sessions
            sessions = Sessions.for_tree(code_root, environ, caller=engine("tick"), warn=warn)
        core, ledger = parts_of(sessions)
        return cls(core, ledger, warn=warn)

    # ------------------------------------------------------------------ the pass

    def sweep(self) -> list[Change]:
        out: list[Change] = []
        out += self._runs()
        out += self._deliveries()
        out += self._held()
        out += self._closures()
        return out

    def _runs(self) -> list[Change]:
        out = []
        now = self._clock().timestamp()
        for entry in self._going():
            run = self._core.latest(entry.id)
            if not self._core.going(run):
                continue
            if run.status == "starting" and now - _epoch(run.started_at) < START_GRACE_S:
                continue
            try:
                if entry.closed and entry.closed_note != DRAIN:
                    after = self._core.stop_run(run.id, f"session closed ({entry.closed_reason or 'closed'})")
                    if not self._core.going(after):
                        out.append(Change("stopped", entry.id, entry.name, run.id, after.status))
                    continue
                after = self._core.check(run.id)
            except SessionError as e:
                self._warn(f"sweep: run {run.id[:8]} of {entry.name or entry.id[:8]}: {e.reason}")
                continue
            if not self._core.going(after):
                out.append(Change("settled", entry.id, entry.name, run.id, after.status, after.lost_cause))
                out += self._after_end(entry, run)
            elif after.budget_alert is not None and run.budget_alert is None:
                out.append(Change("alerted", entry.id, entry.name, run.id, detail=f"{after.budget_alert}"))
        return out

    def _after_end(self, entry: SessionEntry, ended: Run) -> list[Change]:
        """What the end of `ended` led to inside the core (its follow): a new run reading what waited, the closure."""
        out = []
        now = self._db.session(entry.id)
        latest = self._core.latest(entry.id)
        if latest is not None and latest.id != ended.id and latest.n > ended.n:
            out.append(Change("delivered", entry.id, entry.name, latest.id, "resumed"))
        if now is not None and now.closed and not entry.closed:
            out.append(Change("closed", entry.id, entry.name, outcome=now.closed_reason))
        return out

    def _deliveries(self) -> list[Change]:
        out = []
        drained = [e for e in self._db.sessions(closed=True, limit=RECENT_CLOSED) if e.closed_note == DRAIN]
        for entry in [*self._db.sessions(closed=False), *drained]:
            if not self._core.runs(entry.id) or not self._db.messages.count_pending(entry.id):
                continue   # a held start (step 3), or nothing waits
            if self._core.going(self._core.latest(entry.id)):
                continue   # read when that run ends
            try:
                told = self._core.deliver(entry.id, draining=entry.closed)
            except SessionError as e:
                out.append(Change("failed", entry.id, entry.name, detail=e.reason))
                continue
            if told.outcome in ("started", "resumed"):
                out.append(Change("delivered", entry.id, entry.name, told.run, told.outcome))
        return out

    def _held(self) -> list[Change]:
        out = []
        for entry in self._db.messages.held():
            try:
                told = self._core.start_held(entry.id)
            except SessionError as e:
                out.append(Change("failed", entry.id, entry.name, detail=e.reason))
                continue
            if told.outcome == "started":
                out.append(Change("started", entry.id, entry.name, told.run, "started"))
        return out

    def _closures(self) -> list[Change]:
        out = []
        for entry in self._db.sessions(closed=False):
            if not session_life.ephemeral(entry.name or entry.role):
                continue
            latest = self._core.latest(entry.id)
            if latest is None or self._core.going(latest) or self._db.messages.count_pending(entry.id):
                continue
            self._core.close(entry.id, "one-shot")
            out.append(Change("closed", entry.id, entry.name, outcome="one-shot"))
        return out

    # ------------------------------------------------------------------ internal

    def _going(self) -> list[SessionEntry]:
        return [e for status in GOING for e in self._db.sessions(status=status)]



def _epoch(text: str) -> float:
    """An ISO timestamp as epoch seconds (a naive one is Paris time); 0 when it is not one."""
    try:
        when = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return 0.0
    return (when if when.tzinfo else when.replace(tzinfo=PARIS)).timestamp()


def parts_of(sessions) -> "tuple[Core, SqliteSessionStore]":
    """The core and the ledger a writer's `Sessions` holds: the pass and the runner's reports are built over the same ones
    (ADR 0013 D7, D8: the internal settle code is shared). The one place that reaches into `Sessions`."""
    return sessions._core, sessions._ledger
