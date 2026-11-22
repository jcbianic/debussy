"""model: the Host brick's rules, pure. A **reading** is what the machine says at one instant; a **measure** is one of its four
vital signs as a share used (0 to 100, higher is worse) judged against its limits (`LIMITS`), ok, warn or bad; the host's level is
its worst measure's, or its temperatures' when those are worse. Its **strain** is the worst of its CPU and its memory: what a process that waits relieves (the swap and the disk
are its room, which waiting frees not). Its **history** is its samples, gathered in buckets whose width the period sets, each bucket the mean of its
samples, a bucket after a silence marked as such: a missing sample is a hole, never a zero.

    measures(reading)                         the four measures that could be read, each with its level
    worst(measures)                           the host's level
    strain(measures)                          its strain's measure, the worst of the CPU and the memory, or None
    thermal(sensors, pressure)                the temperatures that could be read, each with its level, worst first, and the pressure; or None
    history(readings, period, now)            the points of a period: (24h, 7d, 30d), a bucket each STEP, 30 min, 1 h"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from debussy.kernel.clock import instant, stamp
from debussy.kernel.errors import invalid

type MeasureKey = Literal["cpu", "mem", "swap", "disk"]
type Level = Literal["ok", "warn", "bad"]
type SensorKind = Literal["cpu", "nvme"]
type Period = Literal["24h", "7d", "30d"]

LEVELS: tuple[Level, ...] = ("ok", "warn", "bad")
PERIODS: tuple[Period, ...] = ("24h", "7d", "30d")
STEP = 300  # seconds: the pass records one sample in each slot of STEP seconds
KEEP = timedelta(days=31)  # a sample older is dropped
SPAN: dict[Period, timedelta] = {"24h": timedelta(hours=24), "7d": timedelta(days=7), "30d": timedelta(days=30)}
BUCKET: dict[Period, int] = {"24h": STEP, "7d": 1800, "30d": 3600}  # seconds a point of the period gathers

# (warn, bad), in % used; None: no such level. The former engine's, to recalibrate once a week of samples is read.
LIMITS: dict[MeasureKey, tuple[float, float | None]] = {
    "cpu": (50, 80),  # the higher of the load per core and the CPU pressure (the share of time some task waits for a CPU)
    "mem": (85, 95),  # RAM not available
    "swap": (80, None),
    "disk": (90, 95),  # the disk of the instance's state, as `df` counts it: of what a user may fill
}
# (warn, bad), in °C, by kind of sensor. Inherited, not calibrated; an NVMe cannot be bad until it is.
THERMAL: dict[SensorKind, tuple[float, float | None]] = {"cpu": (85, 95), "nvme": (70, None)}
PRESSURE = (1, 2)  # (warn, bad) of macOS's thermal pressure, 0 to 4
STRAIN: dict[MeasureKey, str] = {"cpu": "cpu", "mem": "mémoire"}  # the measures of the machine's strain, as a person reads them


@dataclass(frozen=True)
class Sensor:
    """One temperature the machine gave: of a `kind` of component, its `label`, in °C (always readable: an unreadable one is no sensor)."""

    kind: SensorKind
    label: str
    celsius: float


@dataclass(frozen=True)
class Reading:
    """The machine at `at`: each number None when it could not be read. Bytes for memory and disk; `cpu_wait` in %."""

    at: str
    cores: int
    load: float | None = None  # the 1-minute load average
    cpu_wait: float | None = None  # avg60 of the CPU pressure's `some` line (Linux)
    mem_total: int | None = None
    mem_available: int | None = None
    swap_total: int | None = None  # None: no swap
    swap_used: int | None = None
    disk_used: int | None = None
    disk_free: int | None = None  # what a user may still write
    sensors: tuple[Sensor, ...] = ()  # the temperatures that could be read (Linux)
    pressure: int | None = None  # the thermal pressure, 0 (nominal) to 4 (macOS, which gives no degrees)

    @property
    def mem_used(self) -> int | None:
        """The memory in use: the total minus what is available; None when either could not be read."""
        return self.mem_total - self.mem_available if self.mem_total is not None and self.mem_available is not None else None


@dataclass(frozen=True)
class Measure:
    key: MeasureKey
    pct: float
    level: Level


@dataclass(frozen=True)
class Temperature:
    sensor: Sensor
    level: Level


@dataclass(frozen=True)
class Thermal:
    """The temperatures that could be read, worst first (by level, then degrees), the thermal pressure (macOS), and the worst's level."""

    level: Level
    pressure: int | None
    temperatures: tuple[Temperature, ...]


def level(key: MeasureKey, pct: float) -> Level:
    warn, bad = LIMITS[key]
    return "bad" if bad is not None and pct >= bad else "warn" if pct >= warn else "ok"


def shares(r: Reading) -> dict[MeasureKey, float]:
    """Each measure's share used that the reading allows, in %, to the tenth."""
    out: dict[MeasureKey, float] = {}
    cpu = [x for x in (100 * r.load / r.cores if r.load is not None and r.cores else None, r.cpu_wait) if x is not None]
    if cpu:
        out["cpu"] = max(cpu)
    if r.mem_total and r.mem_used is not None:
        out["mem"] = 100 * r.mem_used / r.mem_total
    if r.swap_total and r.swap_used is not None:
        out["swap"] = 100 * r.swap_used / r.swap_total
    if r.disk_used is not None and r.disk_free is not None and r.disk_used + r.disk_free:
        out["disk"] = 100 * r.disk_used / (r.disk_used + r.disk_free)
    return {k: round(v, 1) for k, v in out.items()}


def measures(r: Reading) -> list[Measure]:
    return [Measure(k, pct, level(k, pct)) for k, pct in shares(r).items()]


def thermal(sensors: Iterable[Sensor], pressure: int | None = None) -> Thermal | None:
    """The sensors judged against `THERMAL` and ranked from the worst, and the pressure against `PRESSURE`; None when there is neither."""
    ts = sorted(
        (Temperature(x, _temperature_level(x)) for x in sensors), key=lambda t: (LEVELS.index(t.level), t.sensor.celsius), reverse=True
    )
    levels = [t.level for t in ts] + ([_pressure_level(pressure)] if pressure is not None else [])
    return Thermal(max(levels, key=LEVELS.index), pressure, tuple(ts)) if levels else None


def _pressure_level(pressure: int) -> Level:
    warn, bad = PRESSURE
    return "bad" if pressure >= bad else "warn" if pressure >= warn else "ok"


def _temperature_level(x: Sensor) -> Level:
    warn, bad = THERMAL[x.kind]
    return "bad" if bad is not None and x.celsius >= bad else "warn" if x.celsius >= warn else "ok"


def worst(ms: Iterable[Measure]) -> Level:
    return max((m.level for m in ms), key=LEVELS.index, default="ok")


def strain(ms: Iterable[Measure]) -> Measure | None:
    """The worst of the strain's measures, by level then share; None when neither could be read."""
    return max((m for m in ms if m.key in STRAIN), key=lambda m: (LEVELS.index(m.level), m.pct), default=None)


def said(m: Measure | None) -> str:
    """What is strained, in words (`cpu 91 %`); empty while it is ok, or could not be read."""
    return "" if m is None or m.level == "ok" else f"{STRAIN[m.key]} {m.pct:.0f} %"


def checked_period(period: str) -> Period:
    for p in PERIODS:
        if p == period:
            return p
    raise invalid("PERIOD", f"période inconnue : {period} (attendu : {', '.join(PERIODS)})")


def slot(at: str) -> int:
    """The slot of STEP seconds `at` falls in: the pass records a sample in a slot that has none."""
    return int(instant(at).timestamp()) // STEP


@dataclass(frozen=True)
class Point:
    """One bucket of a period: its start, the mean share of each measure over its samples (None: none could be read), and `gap`
    when no sample fell in the bucket before it (a line drawn through it would invent what was not read)."""

    at: str
    cpu: float | None
    mem: float | None
    swap: float | None
    disk: float | None
    gap: bool = False
    cpu_c: float | None = None  # the mean over the bucket of its samples' hottest CPU, in °C, to the tenth
    nvme_c: float | None = None
    pressure: int | None = None  # the worst thermal pressure of the bucket: a level is not averaged


def _mean_c(rs: Sequence[Reading], kind: SensorKind) -> float | None:
    """The mean of the hottest sensor of `kind` of each reading that has one, to the tenth; None when none has."""
    xs = [max(x.celsius for x in r.sensors if x.kind == kind) for r in rs if any(x.kind == kind for x in r.sensors)]
    return round(sum(xs) / len(xs), 1) if xs else None


def history(readings: Sequence[Reading], period: Period, now: datetime) -> list[Point]:
    """The readings of the period before `now`, in buckets of BUCKET[period] seconds, oldest first."""
    width, since = BUCKET[period], now - SPAN[period]
    buckets: dict[int, list[dict[MeasureKey, float]]] = {}
    heat: dict[int, list[Reading]] = {}
    pressures: dict[int, list[int]] = {}
    for r in readings:
        t = instant(r.at)
        if since <= t <= now:
            b = int(t.timestamp()) // width
            buckets.setdefault(b, []).append(shares(r))
            heat.setdefault(b, []).append(r)
            if r.pressure is not None:
                pressures.setdefault(b, []).append(r.pressure)
    points, previous = [], None
    for b in sorted(buckets):
        rows = buckets[b]
        pressures.setdefault(b, [])
        mean = {k: round(sum(xs) / len(xs), 1) if (xs := [x[k] for x in rows if k in x]) else None for k in LIMITS}
        start = stamp(b * width)
        points.append(
            Point(
                start, mean["cpu"], mean["mem"], mean["swap"], mean["disk"], gap=previous is not None and b - previous > 1,
                cpu_c=_mean_c(heat[b], "cpu"), nvme_c=_mean_c(heat[b], "nvme"), pressure=max(pressures[b], default=None),
            )
        )  # fmt: skip
        previous = b
    return points
