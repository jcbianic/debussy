"""quota: the account's quota as Debussy reads it and remembers it, behind `Accounts.quota`, `probe`, `history` and `sample`. No
token is read and no endpoint is called: Claude Code itself reports the quota in the stream of every run (`rate_limit_event`).

    quotas = Quotas(claude, sessions, runtime, ledger, clock=now)
    quotas.read()            Quota: the newest reading, a run's (kept by Session) or the probe's, and how the probe last went. Cheap:
                             the ledger alone
    quotas.probe(force)      when the reading is stale and the probe has not tried for a while (or `force`), the smallest run of
                             Claude Code reports the quota (it spends a little of it); then `read()`
    quotas.sample()          the engine's pass: the newest reading kept in the ledger, one per slot of 5 minutes (the newest of the
                             slot), those older than 31 days dropped
    quotas.history(period)   QuotaHistory: what was kept over the period (24h, 7d, 30d), a series per window

A probe's reading, and how it went, is kept in the ledger (`quota_probe`): the CLI and the gateway are two processes, and both read
it; the probe runs Claude Code in an empty folder of the runtime, with the ledger's lock released."""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path

from debussy.account import model as d
from debussy.account.model import Quota, QuotaHistory, QuotaSampled, QuotaWindow, Reading, Sample, probe_due, quota_of
from debussy.account.provider import Provider
from debussy.account.store import QuotaStore
from debussy.kernel.errors import DomainError
from debussy.kernel.period import KEEP_S, SPAN_S, checked_period, slot
from debussy.kernel.sqlite import Ledger
from debussy.session import Sessions, rate_windows_of


class Quotas:
    def __init__(self, claude: Provider, sessions: Sessions, runtime: Path, ledger: Ledger, *, clock: Callable[[], str]):
        self._claude, self._sessions, self._runtime, self._clock = claude, sessions, runtime, clock
        self._store, self._lock = QuotaStore(ledger), ledger.lock
        self._probing = threading.Lock()  # one probe at a time in this process

    def read(self) -> Quota:
        with self._lock:
            kept, probed_at, problem = self._store.probed()
        try:
            probed = Reading.model_validate_json(kept) if kept else None
        except ValueError:  # written by another version: as if the probe had read nothing
            probed = None
        return quota_of([self._run_reading(), probed], probed_at, problem, self._clock())

    def probe(self, force: bool = False) -> Quota:
        with self._probing:
            if force or probe_due(self.read(), self._clock()):
                self._probe()
        return self.read()

    def sample(self) -> QuotaSampled:
        """The newest reading, kept when it is newer than the last kept; in the same slot of STEP seconds, it replaces that one. Most
        passes find nothing newer: they read, and write nothing; the last kept is read again in the transaction that writes."""
        r = self.read().reading
        with self._lock:
            last = self._store.last()
        if r is None or (last is not None and r.seen_at <= last):
            return QuotaSampled()
        with self._lock, self._store.transaction():
            last = self._store.last()
            if last is not None and r.seen_at <= last:
                return QuotaSampled()
            if last is not None and slot(last) == slot(r.seen_at):
                self._store.drop(last)
            self._store.add(Sample(r.seen_at, w.kind, w.used, w.resets_at) for w in r.windows)
            pruned = self._store.prune(d.before(self._clock(), KEEP_S))
        return QuotaSampled(at=r.seen_at, pruned=pruned)

    def history(self, period: str) -> QuotaHistory:
        p, now = checked_period(period), self._clock()
        with self._lock:
            samples = self._store.since(d.before(now, SPAN_S[p]))
        return d.history(samples, p, now)

    def _probe(self) -> None:
        at = self._clock()
        folder = self._runtime / "probe"  # empty: the probe reads no project's settings or memory
        folder.mkdir(parents=True, exist_ok=True)
        try:
            said = self._claude.probe(folder)
            windows = [QuotaWindow(**w.model_dump()) for w in rate_windows_of(list(said.lines))]
            problem = "" if windows else f"Claude Code n'a pas dit le quota ({said.why})"
        except DomainError as e:
            windows, problem = [], e.why
        reading = Reading(seen_at=at, windows=windows, source="probe").model_dump_json() if windows else None
        with self._lock, self._store.transaction():
            self._store.keep_probe(reading, at, problem)

    def _run_reading(self) -> Reading | None:
        seen = self._sessions.rate_limits()
        if seen is None:
            return None
        windows = [QuotaWindow(**w.model_dump()) for w in seen.windows]
        return Reading(seen_at=seen.seen_at, windows=windows, source="run", session_name=seen.session_name)
