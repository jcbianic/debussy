"""timeline: a card's timeline, its journal told as time, pure: where its time went, state by state.

`timeline` reads what the card left (the lines of its journal; the runs of the sessions it owns and of their sub-sessions; and, line
after line, the decisions only the Director takes that it then awaited) and says it as **phases**, one per state the card went
through: from the line that moved it there to the next, the last one running to the card's end (now, or when it was archived). Lines
written before its first state open a phase of no state, folded into the next when it lasted no time. Each phase, and the whole,
splits its time three ways, which add up to it:

    wait      the Director's wait: while the card awaits a decision (always the Director's) (what its board says after each line), and while
              he has put it aside (from its `paused` line to its `resumed` one, ADR 0059)
    work      a run of one of its sessions going, outside that wait
    system    the rest: nothing runs and nobody is waited for (a full capacity, a session at rest, a card left aside)

A phase's rows are what happened in it, in time: the lines of the journal (but the `state` line that opens it, which says who moved
the card there), the runs that started in it, the Director's waits that began in it, and the jobs its sessions asked of the queue in
it, one row each, with its two durations, never added: its wait in line (asked to started) and its execution (started to ended). A job
asked in one phase and run in the next stays in the first. Friction: a run that failed or was lost, a Director's wait over
LONG_WAIT_S, a decision whose option is not green, a job that ended `failed`, `expired`, `memory` or `lost` (`job_failed`; a cancelled
one is not), and a job that waited over LONG_WAIT_S in line (`long_queue`, its own flag: the row's `friction` is the job's failure). The
jobs change no part of the split: that is the next ticket's. A run's cost is spread over the phases by its time in each.

No I/O, no clock: the end is given."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal

from debussy.card.model import Job, interventions
from debussy.journal import Entry
from debussy.kernel.clock import instant, stamp

LONG_WAIT_S = 20 * 60  # a Director's wait over this is friction
FAILED = ("failed", "lost")  # a run that ended so is friction

JOB_FAILED = ("failed", "expired", "memory", "lost")  # a job that ended so is friction (a cancelled one is not)

type FrictionKind = Literal["failed", "long_wait", "not_green", "job_failed", "long_queue"]
type Span = tuple[int, int]  # [start, end) in seconds since the epoch


@dataclass(frozen=True)
class Run:
    """A run of a session the card owns (or of one of their sub-sessions), as the Session brick reports it."""

    session: str  # its session's id
    name: str  # its session's label, what a person reads (its name is its address)
    n: int
    status: str
    start: str
    end: str | None = None  # None: still going
    cost: float | None = None


@dataclass(frozen=True)
class Wait:
    """A Director's wait: the decisions only the Director takes that the card awaited, from the line that opened it to the one that
    closed it, or to the card's end (`open`: still awaited)."""

    start: str
    end: str
    seconds: int
    decisions: tuple[str, ...]
    open: bool = False


@dataclass(frozen=True)
class Split:
    """A span of time in three parts, in seconds; they add up to it."""

    work: int = 0
    wait: int = 0
    system: int = 0


@dataclass(frozen=True)
class Row:
    """What happened in a phase: a line of the journal, a run that started, or a Director's wait that began."""

    at: str
    entry: Entry | None = None
    run: Run | None = None
    wait: Wait | None = None
    job: Job | None = None
    seconds: int = 0  # a run's or a wait's length, a job's execution
    queued: int = 0  # a job's wait in line
    friction: bool = False
    long_queue: bool = False  # a job that waited in line over LONG_WAIT_S


@dataclass(frozen=True)
class Phase:
    state: str  # empty: before the card's first state
    start: str
    end: str
    split: Split
    cost: float = 0.0
    moved: Entry | None = None  # the `state` line that opened it: who moved the card there
    rows: tuple[Row, ...] = ()
    open: bool = False  # the card is in it now


@dataclass(frozen=True)
class Timeline:
    start: str
    end: str
    live: bool  # the card goes on: its end is now
    split: Split
    cost: float
    phases: tuple[Phase, ...]
    waiting: int = 0  # how long the Director has been awaited, when he is now (seconds)
    friction: dict[FrictionKind, int] = field(default_factory=dict)
    runs: int = 0  # the runs of its sessions, and how many sessions they were of
    sessions: int = 0
    interventions: int = 0  # the Director's lines of its journal on its work (`model.interventions`)


def timeline(
    entries: Sequence[Entry], runs: Sequence[Run], awaited: Sequence[tuple[str, ...]], *, jobs: Sequence[Job] = (), end: str, live: bool
) -> Timeline:
    """The card's timeline: `entries` its journal, in order (its first line opens it); `runs` those of its sessions; `awaited` the
    decisions only the Director takes that the card awaits after each line (as many as `entries`); `jobs` those its sessions asked of the
    queue, live or ended (each a row, in the phase it was asked in; the split does not read them); `end` now, or when it was archived."""
    start = entries[0].at if entries else end
    t0, t1 = _s(start), max(_s(start), _s(end))
    work = _union([(max(t0, _s(r.start)), min(t1, _s(r.end) if r.end else t1)) for r in runs])
    spent = waits(entries, awaited, end, live)
    waited = _union([*((_s(w.start), _s(w.end)) for w in spent), *_pauses(entries, end)])
    busy = _intersect(work, waited)

    def split(a: int, b: int) -> Split:
        wait = _measure(waited, a, b)
        work_ = _measure(work, a, b) - _measure(busy, a, b)
        return Split(work=work_, wait=wait, system=(b - a) - wait - work_)

    bounds = _phases(entries, t0, t1)
    rows: list[list[Row]] = [[] for _ in bounds]
    for i, e in enumerate(entries):
        if e.kind != "state":  # a `state` line opens its phase: it is that phase's, not one of its rows
            rows[_in_order(bounds, i)].append(Row(at=e.at, entry=e, friction=e.kind == "decision" and e.data.get("green") == ""))
    for r in runs:
        span = (max(t0, _s(r.start)), min(t1, _s(r.end) if r.end else t1))
        rows[_in_time(bounds, span[0])].append(Row(at=r.start, run=r, seconds=max(0, span[1] - span[0]), friction=r.status in FAILED))
    for w in spent:
        rows[_in_time(bounds, _s(w.start))].append(Row(at=w.start, wait=w, seconds=w.seconds, friction=w.seconds > LONG_WAIT_S))
    times = {j.id: _job_times(j, t0, t1) for j in jobs}
    for j in jobs:
        queued, ran = times[j.id]
        rows[_in_time(bounds, _s(j.requested))].append(
            Row(
                at=j.requested,
                job=j,
                seconds=ran,
                queued=queued,
                friction=j.ending in JOB_FAILED,
                long_queue=queued > LONG_WAIT_S,
            )
        )
    phases = tuple(
        Phase(
            state=state,
            start=_iso(a),
            end=_iso(b),
            split=split(a, b),
            cost=round(sum(_share(r, a, b, t0, t1) for r in runs), 6),
            moved=moved,
            rows=tuple(sorted(found, key=lambda x: _s(x.at))),  # stable: the journal's order within a second
            open=live and k == len(bounds) - 1,
        )
        for k, ((a, b, state, moved, _), found) in enumerate(zip(bounds, rows, strict=True))
    )
    friction: dict[FrictionKind, int] = {
        "failed": sum(1 for r in runs if r.status in FAILED),
        "long_wait": sum(1 for w in spent if w.seconds > LONG_WAIT_S),
        "not_green": sum(1 for e in entries if e.kind == "decision" and e.data.get("green") == ""),
        "job_failed": sum(1 for j in jobs if j.ending in JOB_FAILED),
        "long_queue": sum(1 for q, _ in times.values() if q > LONG_WAIT_S),
    }
    return Timeline(
        start=start,
        end=_iso(t1),
        live=live,
        split=split(t0, t1),
        cost=round(sum(r.cost or 0.0 for r in runs), 6),
        phases=phases,
        waiting=next((w.seconds for w in spent if w.open), 0),
        friction={k: n for k, n in friction.items() if n},
        runs=len(runs),
        sessions=len({r.session for r in runs}),
        interventions=interventions(entries),
    )


# --------------------------------------------------------------------------------------------------------------- internals


# A phase: its start, its end, its state, the line that opened it, and the place in the journal from which its lines are its own.
type _Bound = tuple[int, int, str, Entry | None, int]


def _phases(entries: Sequence[Entry], t0: int, t1: int) -> list[_Bound]:
    """A phase per `state` line, from it to the next; the lines before the first state open a phase of no state, folded into the next
    when it lasted no time (its lines are then the next one's)."""
    opened = [(i, e) for i, e in enumerate(entries) if e.kind == "state"]
    bounds: list[_Bound] = []
    if not opened or _s(opened[0][1].at) > t0:
        bounds.append((t0, _s(opened[0][1].at) if opened else t1, "", None, 0))
    for k, (i, e) in enumerate(opened):
        a = max(t0, _s(e.at))
        b = _s(opened[k + 1][1].at) if k + 1 < len(opened) else t1
        bounds.append((a, max(a, min(b, t1)), e.text, e, i if bounds else 0))
    return bounds


def _in_order(bounds: list[_Bound], i: int) -> int:
    """The phase a line of the journal falls in, by its place: the last one whose lines begin at or before it."""
    return max(k for k, b in enumerate(bounds) if b[4] <= i)


def _in_time(bounds: list[_Bound], t: int) -> int:
    """The phase an instant falls in: the last one started at or before it (the first, for what came before)."""
    return max((k for k, b in enumerate(bounds) if b[0] <= t), default=0)


def waits(entries: Sequence[Entry], awaited: Sequence[tuple[str, ...]], end: str, live: bool) -> list[Wait]:
    """The Director's waits: each stretch of lines after which the card awaits a decision only he takes, from the line that opened it
    to the one after which it awaits none, or to the card's end (open while the card goes on)."""
    found: list[Wait] = []
    opened: tuple[str, list[str]] | None = None
    for e, now in zip(entries, awaited, strict=True):
        if now and opened is None:
            opened = (e.at, list(now))
        elif now and opened is not None:
            opened[1].extend(x for x in now if x not in opened[1])
        elif not now and opened is not None:
            found.append(_wait(opened[0], e.at, opened[1]))
            opened = None
    if opened is not None:
        found.append(_wait(opened[0], end, opened[1], open=live))
    return found


def _pauses(entries: Sequence[Entry], end: str) -> list[Span]:
    """The stretches the Director held the card aside: from each `paused` line to the next `resumed` one, or to the card's end; a
    `resumed` with no `paused` before it, or a second `paused`, changes nothing."""
    spans: list[Span] = []
    since: int | None = None
    for e in entries:
        if e.kind == "paused" and since is None:
            since = _s(e.at)
        elif e.kind == "resumed" and since is not None:
            spans.append((since, _s(e.at)))
            since = None
    return [*spans, (since, _s(end))] if since is not None else spans


def _job_times(j: Job, t0: int, t1: int) -> tuple[int, int]:
    """A job's two durations, never added: its wait in line, from asked to started (to its end when it was cancelled in line, to the
    timeline's end while it waits), and its execution, from started to its end (or to the timeline's end); both within [t0, t1)."""
    ended = _s(j.ended) if j.ended else t1
    started = _s(j.started) if j.started else ended
    asked = _s(j.requested)

    def within(a: int, b: int) -> int:
        return max(0, min(b, t1) - max(a, t0))

    return within(asked, started), within(started, ended) if j.started else 0


def _wait(start: str, end: str, decisions: list[str], *, open: bool = False) -> Wait:
    return Wait(start=start, end=end, seconds=max(0, _s(end) - _s(start)), decisions=tuple(decisions), open=open)


def _share(r: Run, a: int, b: int, t0: int, t1: int) -> float:
    """The part of a run's cost spent in [a, b): in proportion to its time there (a run that lasted no time, wholly where it began)."""
    if not r.cost:
        return 0.0
    s, e = max(t0, _s(r.start)), min(t1, _s(r.end) if r.end else t1)
    if e <= s:
        return r.cost if a <= s < b or (s == b == t1) else 0.0
    return r.cost * max(0, min(e, b) - max(s, a)) / (e - s)


def _union(spans: list[Span]) -> list[Span]:
    """Spans merged into disjoint ones, in order; empty ones dropped."""
    out: list[Span] = []
    for s, e in sorted(x for x in spans if x[1] > x[0]):
        if out and s <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], e))
        else:
            out.append((s, e))
    return out


def _intersect(xs: list[Span], ys: list[Span]) -> list[Span]:
    """Where two lists of disjoint spans overlap."""
    return _union([(max(a, c), min(b, d)) for a, b in xs for c, d in ys if max(a, c) < min(b, d)])


def _measure(spans: list[Span], a: int, b: int) -> int:
    """How long disjoint spans last within [a, b)."""
    return sum(max(0, min(e, b) - max(s, a)) for s, e in spans)


def _s(at: str) -> int:
    return int(instant(at).timestamp())


def _iso(t: int) -> str:
    """An instant as the ledger stamps it."""
    return stamp(t)
