"""views: what crosses the Host brick's interface, as pydantic models. The CLI prints them, the gateway serves them as JSON, the
console takes their shapes from the gateway's (`core/console/layers/host/app/utils/host.ts`)."""

from __future__ import annotations

from debussy.host import model as d
from debussy.kernel.views import View


class MeasureView(View):
    """One vital sign: its share used, in % (higher is worse), and its level against its limits (`warn`, `bad`: None, no such level)."""

    key: d.MeasureKey
    pct: float
    level: d.Level
    warn: float
    bad: float | None

    @classmethod
    def of(cls, m: d.Measure) -> MeasureView:
        warn, bad = d.LIMITS[m.key]
        return cls(key=m.key, pct=m.pct, level=m.level, warn=warn, bad=bad)


class HostView(View):
    """The machine now: what it says (`model.Reading`, each number None when it could not be read), its measures, its level (the
    worst measure's)."""

    at: str
    cores: int
    load: float | None
    cpu_wait: float | None
    mem_total: int | None
    mem_available: int | None
    mem_used: int | None  # the total minus what is available
    swap_total: int | None
    swap_used: int | None
    disk_used: int | None
    disk_free: int | None
    measures: list[MeasureView]
    level: d.Level

    @classmethod
    def of(cls, r: d.Reading) -> HostView:
        ms = d.measures(r)
        return cls.model_validate({**r.__dict__, "mem_used": r.mem_used, "measures": [MeasureView.of(m) for m in ms], "level": d.worst(ms)})


class PointView(View):
    at: str
    cpu: float | None
    mem: float | None
    swap: float | None
    disk: float | None
    gap: bool  # no sample in the bucket before: the line stops here


class HostHistory(View):
    """A period of samples, from `start` to `end` (now): `step`, the seconds a point gathers (its samples' mean); `since`, the oldest
    sample kept in it (None: none yet)."""

    period: d.Period
    step: int
    start: str
    end: str
    since: str | None
    points: list[PointView]


class Sampled(View):
    """What the pass did: a sample recorded at `at` (empty: the slot had one already), and how many older ones it dropped."""

    at: str = ""
    pruned: int = 0
