"""timeline: a card's timeline, its journal told as time, pure: where its time went, state by state.

`timeline` reads what the card left (the lines of its journal; the runs of the sessions it owns and of their sub-sessions; and, line
after line, the decisions only the Director takes that it then awaited) and says it as **phases**, one per state the card went
through: from the line that moved it there to the next, the last one running to the card's end (now, or when it was archived). Lines
written before its first state open a phase of no state, folded into the next when it lasted no time. Each phase, and the whole,
splits its time five ways, which add up to it. The whole runs to the card's entry into its end (`ended_at`), and so does the delay (`lead`, the one the targets read: the same split); the time after it
(`after`, post-mortem, clean-up) is told apart, its phases marked `after`. At each instant the card is in one of them, the first that applies:

    wait        the Director's wait: while the card awaits a decision (always the Director's) (what its board says after each line), and while
                he has put it aside (from its `paused` line to its `resumed` one, ADR 0059)
    work        a run of one of its sessions going, outside that wait, and not blocked by that session's own foreground job
    job_run     a job of one of its sessions running (it started and has not ended), outside the two above
    job_queued  a job of one of its sessions waiting its place in the queue, outside the three above (it is not the wait for a place on
                the board, which stays `system`)
    system      the rest: nothing runs and nobody is waited for (a full capacity, a session at rest, a card left aside)

A job that is not detached blocks the session that asked it, from `requested` to `ended` (to the end of the timeline while it lives),
and that session alone: `work` is, over the runs, the run's span less the time its own session is blocked. A delegation that works
during its handler's job, or during a detached job, is still at work. The one error, bounded: a Bash cut short by its delay while the run
goes on is counted as job time; `card-handler.toml` imposes `--detach` beyond two minutes, so the case is outside the contract.

A phase's rows are what happened in it, in time: the lines of the journal (but the `state` line that opens it, which says who moved
the card there), the runs that started in it, the Director's waits that began in it, and the jobs its sessions asked of the queue in
it, one row each, with its two durations, never added: its wait in line (asked to started) and its execution (started to ended). A job
asked in one phase and run in the next stays in the first. Friction: a run that failed or was lost, a Director's wait over
LONG_WAIT_S, a decision whose option is not green, a job that ended `failed`, `expired`, `memory` or `lost` (`job_failed`; a cancelled
one is not), and a job that waited over LONG_WAIT_S in line (`long_queue`, its own flag: the row's `friction` is the job's failure). A run's cost is spread over the phases by its time in each.

No I/O, no clock: the end is given."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Literal

from debussy.card.model import Job, interventions
from debussy.journal import Entry
from debussy.kernel.clock import instant, stamp

LONG_WAIT_S = 20 * 60  # a Director's wait over this is friction
LATER = "9999-12-31T23:59:59Z"  # the end of what is not over, when the instant it is read at is not known yet
FAILED = ("failed", "lost")

JOB_FAILED = ("failed", "expired", "memory", "lost")  # a job that ended so is friction (a cancelled one is not)

type FrictionKind = Literal["failed", "long_wait", "not_green", "job_failed", "long_queue"]
type Span = tuple[int, int]


@dataclass(frozen=True)
class Run:
    """A run of a session the card owns (or of one of their sub-sessions), as the Session brick reports it."""

    session: str
    name: str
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
    """A span of time in five parts, in seconds; they add up to it (`total`)."""

    work: int = 0
    job_run: int = 0
    job_queued: int = 0
    wait: int = 0
    system: int = 0

    @property
    def total(self) -> int:
        return self.work + self.job_run + self.job_queued + self.wait + self.system

    @property
    def net(self) -> int:
        """The span less the Director's wait and the pause: work, jobs and system, the one definition of a net stay (ADR 0078, D2, D11)."""
        return self.work + self.job_run + self.job_queued + self.system

    @property
    def active(self) -> int:
        """What the card's sessions did: work and jobs, with no `system` (a place awaited on the board is none of it): the drain's time
        (card 175, ADR 0078, D11)."""
        return self.work + self.job_run + self.job_queued


@dataclass(frozen=True)
class Row:
    """What happened in a phase: a line of the journal, a run that started, or a Director's wait that began."""

    at: str
    entry: Entry | None = None
    run: Run | None = None
    wait: Wait | None = None
    job: Job | None = None
    seconds: int = 0
    queued: int = 0
    friction: bool = False
    long_queue: bool = False


@dataclass(frozen=True)
class Phase:
    state: str
    start: str
    end: str
    split: Split
    cost: float = 0.0
    moved: Entry | None = None
    rows: tuple[Row, ...] = ()
    open: bool = False
    after: bool = False  # it opened at or after the card's entry into its end: its time is the time after the end


@dataclass(frozen=True)
class Timeline:
    start: str
    end: str
    live: bool
    split: Split
    cost: float
    phases: tuple[Phase, ...]
    waiting: int = 0
    friction: dict[FrictionKind, int] = field(default_factory=dict)
    runs: int = 0
    sessions: int = 0
    interventions: int = 0
    lead: Split | None = None  # the same measure as `split` (the total stops at the end); None says "no delay": the card failed
    after: int = 0  # the seconds from its entry into its end to `end` (post-mortem, clean-up): outside `split`


def timeline(
    entries: Sequence[Entry],
    runs: Sequence[Run],
    awaited: Sequence[tuple[str, ...]],
    *,
    jobs: Sequence[Job] = (),
    end: str,
    live: bool,
    outcome: Callable[[str], str] = lambda _: "",
) -> Timeline:
    """The card's timeline: `entries` its journal, in order (its first line opens it); `runs` those of its sessions; `awaited` the
    decisions only the Director takes that the card awaits after each line (as many as `entries`); `jobs` those its sessions asked of the
    queue, live or ended (each a row, in the phase it was asked in; the split does not read them); `end` now, or when it was archived.
    `outcome`: how the card's board says a state ends (`success`, `failure`, empty for one under way; none by default). The delay
    (`lead`, the same five parts from the birth to the card's entry into the end it rests in, `ended_at`) stops there, `end` for a card
    under way; none for one that failed, which has no delay."""
    start = entries[0].at if entries else end
    t0, t1 = _s(start), max(_s(start), _s(end))
    ended = ended_at(entries, outcome)
    fin = min(t1, max(t0, _s(ended))) if ended else t1
    failed = bool(entries) and outcome(_last_state(entries)) == "failure"
    spent = waits(entries, awaited, end, live)
    waited = _apart(spent, _pauses(entries, end))
    blocked = {
        s: _union([(max(t0, _s(j.requested)), min(t1, _s(j.ended) if j.ended else t1)) for j in jobs if j.owner == s and not j.detached])
        for s in {j.owner for j in jobs}
    }
    work = _union(
        [x for r in runs for x in _minus([(max(t0, _s(r.start)), min(t1, _s(r.end) if r.end else t1))], blocked.get(r.session, []))]
    )
    work = _minus(work, waited)
    times = {j.id: _job_times(j, t0, t1) for j in jobs}
    running = _minus(_union([_run_span(j, t0, t1) for j in jobs]), _union([*waited, *work]))
    queued = _minus(_union([_queue_span(j, t0, t1) for j in jobs]), _union([*waited, *work, *running]))

    def split(a: int, b: int) -> Split:
        wait, work_, run_, queue_ = (_measure(x, a, b) for x in (waited, work, running, queued))
        return Split(work=work_, job_run=run_, job_queued=queue_, wait=wait, system=(b - a) - wait - work_ - run_ - queue_)

    whole = split(t0, fin)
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
    for j in jobs:
        line, ran = times[j.id]
        rows[_in_time(bounds, _s(j.requested))].append(
            Row(
                at=j.requested,
                job=j,
                seconds=ran,
                queued=line,
                friction=j.ending in JOB_FAILED,
                long_queue=line > LONG_WAIT_S,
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
            rows=tuple(sorted(found, key=lambda x: _s(x.at))),
            open=live and k == len(bounds) - 1,
            after=bool(ended) and a >= fin,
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
        split=whole,
        lead=None if failed else whole,
        after=t1 - fin,
        cost=round(sum(r.cost or 0.0 for r in runs), 6),
        phases=phases,
        waiting=next((w.seconds for w in spent if w.open), 0),
        friction={k: n for k, n in friction.items() if n},
        runs=len(runs),
        sessions=len({r.session for r in runs}),
        interventions=interventions(entries),
    )


@dataclass(frozen=True)
class Stay:
    """The time a card under way has spent in the state it is in, which runs on with the clock: since when (`start`), and the stretches
    the Director's waits and its pauses took of it (`waited`), one that is not over running to `LATER`."""

    start: int
    waited: tuple[Span, ...]

    def net(self, now: str) -> int:
        """Its net time at `now`: the `Split.net` of the phase that `timeline` leaves open."""
        end = max(self.start, _s(now))
        return end - self.start - _measure(self.waited, self.start, end)


def stay(entries: Sequence[Entry], awaited: Sequence[tuple[str, ...]]) -> Stay:
    """Where the card's open phase stands (`timeline`'s `entries` and `awaited`), read once and then told at any instant."""
    born = entries[0].at if entries else LATER
    start = max(_s(born), _s(next((e.at for e in reversed(entries) if e.kind == "state"), born)))
    return Stay(start, tuple(x for x in _apart(waits(entries, awaited, LATER, True), _pauses(entries, LATER)) if x[1] > start))


def ended_at(entries: Sequence[Entry], outcome: Callable[[str], str]) -> str:
    """When the card entered the end it rests in: the first `state` line of the last unbroken run of end states (`outcome(state)` not
    empty); empty when its last state is not an end. Reads the `state` lines alone: the whole journal or those lines only."""
    since = ""
    for e in entries:
        if e.kind != "state":
            continue
        since = (since or e.at) if outcome(e.text) else ""
    return since


def _last_state(entries: Sequence[Entry]) -> str:
    return next((e.text for e in reversed(entries) if e.kind == "state"), "")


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


def _apart(waited: Sequence[Wait], paused: Sequence[Span]) -> list[Span]:
    """What the net time leaves out: the Director's waits and the stretches he held the card aside, merged."""
    return _union([*((_s(w.start), _s(w.end)) for w in waited), *paused])


def _queue_span(j: Job, t0: int, t1: int) -> Span:
    """A job's wait in line, from asked to started (to its end when it was cancelled in line, to the timeline's end while it waits),
    within [t0, t1)."""
    ended = _s(j.ended) if j.ended else t1
    return (max(t0, _s(j.requested)), min(t1, _s(j.started) if j.started else ended))


def _run_span(j: Job, t0: int, t1: int) -> Span:
    """A job's execution, from started to its end (or to the timeline's end), within [t0, t1); empty when it never started."""
    if not j.started:
        return (t0, t0)
    return (max(t0, _s(j.started)), min(t1, _s(j.ended) if j.ended else t1))


def _job_times(j: Job, t0: int, t1: int) -> tuple[int, int]:
    """A job's two durations, never added: its wait in line and its execution, within [t0, t1)."""
    (a, b), (c, d) = _queue_span(j, t0, t1), _run_span(j, t0, t1)
    return max(0, b - a), max(0, d - c)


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


def _minus(xs: list[Span], ys: list[Span]) -> list[Span]:
    """What of disjoint spans `xs` is outside the disjoint spans `ys`, in order."""
    out: list[Span] = []
    for a, b in xs:
        for c, d in sorted(ys):
            if d <= a or c >= b:
                continue
            if c > a:
                out.append((a, c))
            a = max(a, d)
            if a >= b:
                break
        if a < b:
            out.append((a, b))
    return out


def _measure(spans: Sequence[Span], a: int, b: int) -> int:
    """How long disjoint spans last within [a, b)."""
    return sum(max(0, min(e, b) - max(s, a)) for s, e in spans)


def _s(at: str) -> int:
    return int(instant(at).timestamp())


def _iso(t: int) -> str:
    """An instant as the ledger stamps it."""
    return stamp(t)
