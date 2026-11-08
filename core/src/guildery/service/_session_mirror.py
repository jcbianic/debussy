"""_session_mirror: `Sessions` keeps the session ledger (ADR 0012) up to date as a side effect of what it already does.

The run files (`runtime/sessions/<run>.json`) stay the authority until their readers move to the ledger; until then the
ledger is written best effort: a ledger that cannot be written never stops a run from starting, ending or being stopped (the
failure is warned once on the caller's stderr). A run the ledger does not know (started before it existed) is skipped."""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from guildery.domain import session_ledger as d
from guildery.domain.session_ledger import Caller, engine
from guildery.service.session_ledger import LedgerError, SessionLedger

if TYPE_CHECKING:
    from guildery.service.sessions import Sessions

_LIFE = engine("sessions")   # who writes a run's life: the start, the end, the stop


class SessionMirror:
    def __init__(self, owner: "Sessions"):
        self._o = owner
        self._ledger: Optional[SessionLedger] = None
        self._warned = False

    def opened(self, rec: dict, prev: Optional[dict]) -> None:
        """A run is on record: its session is created, or (a resume) gets its next run."""
        def write(ledger: SessionLedger) -> None:
            key = rec.get("session") or rec["id"]
            scope = rec.get("scope") if isinstance(rec.get("scope"), dict) else {}
            if ledger.get(key) is None:
                ledger.create(self._caller(), id=key, run_id=rec["id"], role=rec["role"], worker=bool(rec.get("worker")),
                              backend=rec.get("agent") or "claude", cwd=rec.get("cwd") or "", model=rec.get("model") or "",
                              title=rec.get("title") or "", context=rec.get("context") or "", board=rec.get("board") or "",
                              release=scope.get("release") or "", dept=scope.get("dept") or "", thread=rec.get("thread") or "",
                              items=tuple(scope.get("items") or ()), budget_usd=rec.get("budget_usd"), alert_usd=rec.get("alert_usd"))
            else:
                ledger.open_run(self._caller(), key, rec["id"], resumed_from=(prev or {}).get("id") or "")
        self._do(write)

    def started(self, rec: dict) -> None:
        """The run's process is up (its runner's pid is on record)."""
        self._do(lambda ledger: ledger.start_run(_LIFE, rec["id"], pid=rec.get("pid"), transcript=rec.get("transcript")))

    def ended(self, rec: dict) -> None:
        """The record says the run ended (done, failed, stopped or lost): the ledger follows."""
        status = rec.get("status")
        if status in d.ENDED:
            self._do(lambda ledger: ledger.settle_run(_LIFE, rec["id"], status, cost_usd=rec.get("cost_usd"), turns=rec.get("turns"),
                                                      result=(rec.get("result") or "")[:2000]))

    # ------------------------------------------------------------------ internal

    def _do(self, write) -> None:
        try:
            if self._ledger is None:
                self._ledger = SessionLedger.for_tree(self._o._home, clock=self._o._clock, db=self._o._settings.get("SESSIONS_DB"))
            write(self._ledger)
        except LedgerError:
            pass   # a run or session the ledger does not hold (from before it), or one it already holds: nothing to mirror
        except Exception as e:   # the ledger is a mirror for now: never in the way; said once, tried again at the next write
            if not self._warned:
                self._warned = True
                self._o._warn(f"session ledger not written ({type(e).__name__}: {e})")

    def _caller(self) -> Caller:
        """Who is asking, as declared by the environment (never checked): the session the caller runs in, else unknown."""
        sid = self._o._environ.get("GUILDERY_SESSION_ID") or ""
        if not sid:
            return Caller()
        rec = self._o._store.read(self._o._file(sid))   # GUILDERY_SESSION_ID names a run: its record says its session
        rec = rec if isinstance(rec, dict) else {}
        return Caller("session", session=rec.get("session") or sid, role=rec.get("role") or "")
