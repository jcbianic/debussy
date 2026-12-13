"""quota: the account's quota as Debussy reads it and remembers it, behind `Accounts.quota`, `probe`, `history` and `sample`. No
token is read and no endpoint is called: Claude Code itself reports the quota in the stream of every run (`rate_limit_event`).

    quotas = Quotas(meter, harness, ledger, clock=now, runs=sessions.rate_limits)
    quotas.read()            Quota: the newest reading, a run's (kept by Session) or the probe's, and how the probe last went. Cheap:
                             the ledger alone
    quotas.probe(force)      when the reading is stale and the probe has not tried for a while (or `force`), the harness's meter
                             measures the quota (for Claude Code, its smallest run: it spends a little of it); then `read()`
    quotas.forget()          what the probe kept is forgotten (a login: the failure of before says nothing of the account now)
    quotas.sample()          the engine's pass: the newest reading kept in the ledger, one per slot of 5 minutes (the newest of the
                             slot), those older than 31 days dropped
    quotas.history(period)   QuotaHistory: what was kept over the period (24h, 7d, 30d), a series per window

A probe's reading, and how it went, is kept in the ledger (`quota_probe`): the CLI and the gateway are two processes, and both read
it; the measure is made with the ledger's lock released. The tables are those of one harness (`QuotaStore`); `runs` says what its runs
saw of the quota (Claude's alone: `Sessions.rate_limits`)."""

from __future__ import annotations

import threading
from collections.abc import Callable, Sequence
from typing import Any, Protocol

from debussy.account import model as d
from debussy.account.model import Quota, QuotaHistory, QuotaSampled, QuotaWindow, Reading, Sample, probe_due, quota_of
from debussy.account.provider import Meter
from debussy.account.store import QuotaStore
from debussy.kernel.errors import DomainError
from debussy.kernel.period import KEEP_S, SPAN_S, checked_period, slot
from debussy.kernel.sqlite import Ledger


class Seen(Protocol):
    """What the runs of a harness saw of the quota, as `Sessions.rate_limits` gives it: when, by which session, and the windows (views,
    each with a `model_dump` that a QuotaWindow takes)."""

    @property
    def seen_at(self) -> str: ...
    @property
    def session_name(self) -> str: ...
    @property
    def windows(self) -> Sequence[Any]: ...


class Quotas:
    def __init__(
        self,
        meter: Meter,
        harness: str,
        ledger: Ledger,
        *,
        clock: Callable[[], str],
        runs: Callable[[], Seen | None] = lambda: None,
    ):
        self._meter, self._runs, self._clock = meter, runs, clock
        self._store, self._lock = QuotaStore(ledger, harness), ledger.lock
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

    def forget(self) -> None:
        """What the probe kept, its reading and how it went (not the history): a login makes it of another account, and a failure kept
        from before it says nothing of this one. Waits for a probe under way, which would write its answer after."""
        with self._probing, self._lock, self._store.transaction():
            self._store.forget_probe()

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
        try:
            measured = self._meter.measure()
            read = Reading(seen_at=at, windows=list(measured.windows), source=measured.source, blank=measured.blank)
            reading, problem = read.model_dump_json(), ""
        except DomainError as e:
            reading, problem = None, e.why
        with self._lock, self._store.transaction():
            self._store.keep_probe(reading, at, problem)

    def _run_reading(self) -> Reading | None:
        seen = self._runs()
        if seen is None:
            return None
        windows = [QuotaWindow(**w.model_dump()) for w in seen.windows]
        return Reading(seen_at=seen.seen_at, windows=windows, source="run", session_name=seen.session_name)
