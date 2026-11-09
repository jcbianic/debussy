"""quota: the account's quota as Debussy reads it and remembers it, behind `Accounts.quota`, `probe`, `history` and `sample`. No
token is read and no endpoint is called: Claude Code itself reports the quota in the stream of every run (`rate_limit_event`).

    quotas = Quotas(claude, sessions, runtime, ledger, clock=now)
    quotas.read()            Quota: the newest reading, a run's (kept by Session) or the probe's, and how the probe last went. Cheap:
                             the ledger and one small file
    quotas.probe(force)      when the reading is stale and the probe has not tried for a while (or `force`), the smallest run of
                             Claude Code reports the quota (it spends a little of it); then `read()`
    quotas.sample()          the engine's pass: the newest reading kept in the ledger, one per slot of 5 minutes (the newest of the
                             slot), those older than 31 days dropped
    quotas.history(period)   QuotaHistory: what was kept over the period (24h, 7d, 30d), a series per window

A probe's reading, and how it went, is kept in `<runtime>/quota.json`: the CLI and the gateway are two processes, and both see it."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable
from pathlib import Path

from debussy.account import model as d
from debussy.account.claude import Claude
from debussy.account.model import Quota, QuotaHistory, QuotaSampled, QuotaWindow, Reading, Sample, probe_due, quota_of
from debussy.account.store import QuotaStore
from debussy.kernel.errors import DomainError
from debussy.kernel.sqlite import Ledger
from debussy.session import Sessions, rate_windows_of

FILE = "quota.json"


class Quotas:
    def __init__(self, claude: Claude, sessions: Sessions, runtime: Path, ledger: Ledger, *, clock: Callable[[], str]):
        self._claude, self._sessions, self._runtime, self._clock = claude, sessions, runtime, clock
        self._store, self._lock = QuotaStore(ledger), ledger.lock
        self._probing = threading.Lock()  # one probe at a time in this process

    def read(self) -> Quota:
        kept = self._kept()
        try:
            probed = Reading.model_validate(kept["reading"]) if kept.get("reading") else None
        except ValueError:  # a file written by another version: as if the probe had read nothing
            probed = None
        at = kept.get("probed_at")
        return quota_of([self._run_reading(), probed], at if isinstance(at, str) else None, str(kept.get("problem", "")), self._clock())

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
            if last is not None and d.slot(last) == d.slot(r.seen_at):
                self._store.drop(last)
            self._store.add(Sample(r.seen_at, w.kind, w.used, w.resets_at) for w in r.windows)
            pruned = self._store.prune(d.before(self._clock(), d.KEEP_S))
        return QuotaSampled(at=r.seen_at, pruned=pruned)

    def history(self, period: str) -> QuotaHistory:
        p, now = d.checked_period(period), self._clock()
        with self._lock:
            samples = self._store.since(d.before(now, d.SPAN_S[p]))
        return d.history(samples, p, now)

    def _probe(self) -> None:
        kept, at = self._kept(), self._clock()
        folder = self._runtime / "probe"  # empty: the probe reads no project's settings or memory
        folder.mkdir(parents=True, exist_ok=True)
        try:
            said = self._claude.probe(folder)
            windows = [QuotaWindow(**w.model_dump()) for w in rate_windows_of(said.out.splitlines())]
            problem = "" if windows else f"Claude Code n'a pas dit le quota ({said.last})"
        except DomainError as e:
            windows, problem = [], e.why
        if windows:
            kept["reading"] = Reading(seen_at=at, windows=windows, source="probe").model_dump()
        kept.update(probed_at=at, problem=problem)
        (self._runtime / FILE).write_text(json.dumps(kept))

    def _kept(self) -> dict[str, object]:
        try:
            got = json.loads((self._runtime / FILE).read_text())
        except OSError, ValueError:
            return {}
        return got if isinstance(got, dict) else {}

    def _run_reading(self) -> Reading | None:
        seen = self._sessions.rate_limits()
        if seen is None:
            return None
        windows = [QuotaWindow(**w.model_dump()) for w in seen.windows]
        return Reading(seen_at=seen.seen_at, windows=windows, source="run", session_name=seen.session_name)
