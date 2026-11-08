"""session_ledger: the ledger of Claude Code sessions and their runs (ADR 0012). The one writer.

    ledger = SessionLedger.for_tree(home)
    ledger.create(caller, id=uuid, run_id=rid, role="card-d18", title="…")      # the session and its first run, before the launch
    ledger.start_run(caller, rid, pid=1234)                                      # the process is up
    ledger.settle_run(caller, rid, "done", cost_usd=0.4, result="…")            # the run ended; the session's roll-up follows
    ledger.open_run(caller, uuid, rid2, resumed_from=rid)                        # a resume: run 2 of the same session

Each write is one transaction with its line in the `events` trail. The caller is whoever the CLI declared (never checked here).
`LedgerError` is a refusal of the ledger's own rules (an unknown session, a session already running)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable, Mapping, Optional

from guildery.domain import session_ledger as d
from guildery.domain.moment import PARIS
from guildery.domain.session_ledger import Caller, Event, Run, SessionEntry
from guildery.repository.session_store import SqliteSessionStore
from guildery.repository.settings import Settings


class LedgerError(Exception):
    """A write the ledger refuses; `code` is the control plane's exit code (1 not found, 2 invalid, 4 busy)."""

    def __init__(self, reason: str, code: int = 1):
        super().__init__(reason)
        self.reason, self.code = reason, code


class SessionLedger:
    def __init__(self, store: SqliteSessionStore, clock: Optional[Callable[[], datetime]] = None):
        self._store = store
        self._clock = clock or (lambda: datetime.now(PARIS))

    @classmethod
    def for_tree(cls, home: Path | str, environ: Optional[Mapping[str, str]] = None, *, readonly: bool = False,
                 clock: Optional[Callable[[], datetime]] = None, db: str = "") -> "SessionLedger":
        """The ledger of a tree. `home` is the state's own folder, unless `environ` is given: then it is the code tree and the
        state is where its guildery.conf says (GUILDERY_HOME), as for `Sessions.for_tree`. `db`, or the setting SESSIONS_DB
        (like SESSIONS and LOGS for the run files), moves the file from `<state>/memory/log/sessions.sqlite`. `readonly`: a
        reader (an absent file is an empty ledger)."""
        if environ is not None:
            settings = Settings.load(Path(home), dict(environ))
            home, db = settings.get("GUILDERY_HOME") or home, db or settings.get("SESSIONS_DB")
        return cls(SqliteSessionStore(db or Path(home) / d.SESSIONS_DB, readonly=readonly), clock)

    def create(self, caller: Caller, *, id: str, run_id: str, role: str, kind: str = "", worker: bool = False, backend: str = "claude",
               cwd: str = "", model: str = "", title: str = "", context: str = "", board: str = "", release: str = "", dept: str = "",
               thread: str = "", items: tuple[str, ...] = (), budget_usd: Optional[float] = None,
               alert_usd: Optional[float] = None) -> SessionEntry:
        """A session and its first run (`starting`), written before the process launches."""
        now = self._now()
        entry = SessionEntry(id=id, role=role, kind=kind or d.kind_of(role, worker), backend=backend, status="starting", started_at=now,
                             requester=caller, cwd=cwd, model=model, title=title, context=context, board=board, release=release,
                             dept=dept, thread=thread, items=tuple(items), budget_usd=budget_usd, alert_usd=alert_usd)
        with self._store.transaction():
            if self._store.session(id):
                raise LedgerError(f"session {id} exists", 2)
            self._fresh(run_id)
            self._store.save_session(entry)
            self._store.save_run(Run(run_id, id, 1, "starting", now, caller))
            self._trail(caller, "session.create", id, run_id)
        return entry

    def open_run(self, caller: Caller, session: str, run_id: str, *, resumed_from: str = "") -> Run:
        """Run n+1 of a session (a resume or a message to an idle one). Refused while a run of it goes."""
        now = self._now()
        with self._store.transaction():
            entry = self._store.session(session)
            if entry is None:
                raise LedgerError(f"no such session: {session}", 1)
            self._fresh(run_id)
            runs = self._store.runs(session)
            if busy := next((r for r in runs if r.status in ("starting", "running")), None):
                raise LedgerError(f"session {session} is running (run {busy.id}): tell it instead", 4)
            run = Run(run_id, session, len(runs) + 1, "starting", now, caller, resumed_from=resumed_from)
            self._store.save_run(run)
            self._store.save_session(self._rolled(entry, [*runs, run]))
            self._trail(caller, "run.open", session, run_id)
        return run

    def start_run(self, caller: Caller, run_id: str, *, pid: Optional[int] = None, transcript: Optional[str] = None) -> Run:
        """The run's process is up: `running`. Only a run still `starting` moves: one that already ended (a process that died at
        once and was settled before the spawner got here) is left as it is."""
        with self._store.transaction():
            run, runs = self._find(run_id)
            if run.status != "starting":
                return run
            started = Run(**{**_fields(run), "status": "running", "pid": pid, "transcript": transcript or run.transcript})
            self._store.save_run(started)
            self._store.save_session(self._rolled(self._entry(run.session), [started if r.id == run_id else r for r in runs]))
            self._trail(caller, "run.start", run.session, run_id)
        return started

    def settle_run(self, caller: Caller, run_id: str, status: str, *, cost_usd: Optional[float] = None, turns: Optional[int] = None,
                   result: str = "") -> SessionEntry:
        """The run ended (`done|failed|stopped|lost`); the session's status, end and cost follow from its runs. A run that already
        ended is never settled again: the first end stands (a stop of a finished run, a loss another process settled first)."""
        if status not in d.ENDED:
            raise LedgerError(f"settle: one of {'|'.join(d.ENDED)}, not {status}", 2)
        with self._store.transaction():
            run, runs = self._find(run_id)
            if run.status in d.ENDED:
                return self._entry(run.session)
            settled = Run(**{**_fields(run), "status": status, "ended_at": self._now(), "cost_usd": cost_usd,
                             "turns": turns, "result": result})
            self._store.save_run(settled)
            entry = self._rolled(self._entry(run.session), [settled if r.id == run_id else r for r in runs])
            self._store.save_session(entry)
            self._trail(caller, "run.settle", run.session, run_id, outcome=status)
        return entry

    def get(self, id: str) -> Optional[SessionEntry]:
        return self._store.session(id)

    def list(self, *, limit: int = 0, **equals: str) -> list[SessionEntry]:
        """Sessions, newest first, filtered by equality on status, role, kind, backend, requester_session, requester_kind,
        context, board, release, dept or thread."""
        return self._store.sessions(limit=limit, **equals)

    def runs(self, session: str = "", *, id: str = "") -> list[Run]:
        """The runs of a session, oldest first; or, with `id`, the one run of that id (zero or one)."""
        return self._store.runs(session, id=id)

    # ------------------------------------------------------------------ internal

    def _now(self) -> str:
        return self._clock().isoformat(timespec="seconds")

    def _trail(self, caller: Caller, verb: str, session: str, run: str, outcome: str = "ok") -> None:
        self._store.log(Event(self._now(), caller, verb, session, run, outcome))

    def _fresh(self, run_id: str) -> None:
        if self._store.runs(id=run_id):
            raise LedgerError(f"run {run_id} exists", 2)

    def _entry(self, id: str) -> SessionEntry:
        entry = self._store.session(id)
        if entry is None:
            raise LedgerError(f"no such session: {id}", 1)
        return entry

    def _find(self, run_id: str) -> tuple[Run, list[Run]]:
        found = self._store.runs(id=run_id)
        if not found:
            raise LedgerError(f"no such run: {run_id}", 1)
        return found[0], self._store.runs(found[0].session)

    @staticmethod
    def _rolled(entry: SessionEntry, runs: list[Run]) -> SessionEntry:
        status, ended, cost = d.rollup(runs)
        return SessionEntry(**{**_fields(entry), "status": status, "ended_at": ended, "cost_usd": cost})


def _fields(x) -> dict:
    return {f: getattr(x, f) for f in x.__dataclass_fields__}
