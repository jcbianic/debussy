"""service: `Host`, the deep module of the Host brick: the machine Debussy runs on, read now and remembered.

  now()             the machine read now: its numbers, its four measures and their levels, its level. Touches no ledger: the
                    console may poll it
  history(period)   its samples over the period (24h, 7d, 30d), in buckets, each the mean of its samples, a silence marked as a gap
  sample()          the engine's pass: one reading recorded in each slot of `STEP` seconds (5 min), those older than
                    `KEEP_S` (31 days) dropped

The machine is read with the ledger's lock released (it reads files); the slot is checked again in the transaction that writes, so
two passes never record the same slot twice."""

from __future__ import annotations

from collections.abc import Callable

from debussy.host import model as d
from debussy.host.store import HostStore
from debussy.host.views import HostHistory, HostView, PointView, Sampled
from debussy.kernel.clock import instant, now, shifted
from debussy.kernel.period import BUCKET_S, KEEP_S, SPAN_S, checked_period, slot
from debussy.kernel.sqlite import Ledger

type Probe = Callable[[str], d.Reading]  # the machine read at an instant


class Host:
    def __init__(self, ledger: Ledger, probe: Probe, *, clock: Callable[[], str] = now):
        self._store, self._probe, self._clock, self._lock = HostStore(ledger), probe, clock, ledger.lock

    def now(self) -> HostView:
        return HostView.of(self._probe(self._clock()))

    def history(self, period: str) -> HostHistory:
        p, end = checked_period(period), self._clock()
        start = shifted(end, -SPAN_S[p])
        with self._lock:
            readings = self._store.since(start)
        points = [PointView.model_validate(x) for x in d.history(readings, p, instant(end))]
        return HostHistory(period=p, step=BUCKET_S[p], start=start, end=end, since=readings[0].at if readings else None, points=points)

    def sample(self) -> Sampled:
        at = self._clock()
        with self._lock:
            if self._recorded(at):
                return Sampled()
        reading = self._probe(at)
        with self._lock, self._store.transaction():
            if self._recorded(at):
                return Sampled()
            self._store.add(reading)
            pruned = self._store.prune(shifted(at, -KEEP_S))
        return Sampled(at=at, pruned=pruned)

    def _recorded(self, at: str) -> bool:
        last = self._store.last()
        return last is not None and slot(last) == slot(at)
