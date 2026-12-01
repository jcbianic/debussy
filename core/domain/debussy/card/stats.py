"""stats: what a board has cost and delivered, pure. `tally` reads its cards (each as `Seen`), the runs of their sessions and the
clock's now, and says the figures a board's rail shows; a figure with nothing to be drawn from is None, not zero.

Windows are fixed: the cost over `DAY` and `WEEK` before now, the delivery and the failure rate over `MONTH`."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise

from debussy.cycle.model import Gap
from debussy.kernel.clock import instant, seconds, shifted

DAY, WEEK, MONTH = 86_400, 7 * 86_400, 30 * 86_400


@dataclass(frozen=True)
class Seen:
    """A card as the figures read it: how it ended on its board (`outcome`: "success", "failure", "" under way), when it was born and
    when it reached its state (`ended`, meaningful once it has ended), and what its runs cost and its card type."""

    outcome: str
    born: str
    ended: str
    cost: float
    type: str = ""
    card: int = 0


@dataclass(frozen=True)
class Tally:
    cost_24h: float
    cost_7d: float
    cost: float
    budget_per_card: float | None
    delivery_median: int | None
    failure_rate: float | None
    delivered: int
    failed: int
    running: int


def tally(cards: Sequence[Seen], runs: Sequence[tuple[str, float]], now: str) -> Tally:
    """The figures of `cards`; `runs` are (started at, cost) of every run of their sessions. Cost: the runs started within each window.
    Budget: the lifetime cost of a card that ended, on average. Delivery: the median seconds from birth to a success reached within
    30 days. Failure rate: the cards that ended in failure within 30 days over those that ended then."""
    ended = [c for c in cards if c.outcome]
    recent = [c for c in ended if seconds(c.ended, now) <= MONTH]
    delivered = [round(seconds(c.born, c.ended)) for c in recent if c.outcome == "success"]
    median = _median(delivered)
    day, week = _costs(runs, now)
    return Tally(
        cost_24h=day,
        cost_7d=week,
        cost=round(sum(cost for _, cost in runs), 6),
        budget_per_card=round(sum(c.cost for c in ended) / len(ended), 6) if ended else None,
        delivery_median=None if median is None else round(median),
        failure_rate=sum(c.outcome == "failure" for c in recent) / len(recent) if recent else None,
        delivered=sum(c.outcome == "success" for c in ended),
        failed=sum(c.outcome == "failure" for c in ended),
        running=len(cards) - len(ended),
    )


HISTORY = 30  # the cards a type's history keeps


@dataclass(frozen=True)
class Point:
    """One card of a type's history: its id and its figure (dollars for a cost, seconds for a lead)."""

    card: int
    value: float


@dataclass(frozen=True)
class History:
    """What the last 30 cards of one type that ended read, oldest first: `cost` of each (successes and failures), `lead` of those that
    succeeded (seconds from birth to success). Their medians are None where nothing draws them."""

    cost: tuple[Point, ...] = ()
    lead: tuple[Point, ...] = ()

    @property
    def cards(self) -> int:
        return len(self.cost)

    @property
    def cost_median(self) -> float | None:
        return median(self.cost)

    @property
    def lead_median(self) -> float | None:
        return median(self.lead)


def history(cards: Sequence[Seen], type: str) -> History:
    """The history of `type` in `cards`, the one definition of it: the 30 last cards that ended for the cost, the 30 last that
    succeeded for the lead, however long ago (a card under way, or of another type, is in none), oldest first."""
    done = sorted((c for c in cards if c.type == type and c.outcome), key=lambda c: (c.ended, c.card))
    wins = [c for c in done if c.outcome == "success"]
    return History(
        cost=tuple(Point(c.card, c.cost) for c in done[-HISTORY:]),
        lead=tuple(Point(c.card, round(seconds(c.born, c.ended))) for c in wins[-HISTORY:]),
    )


def median(points: Sequence[Point]) -> float | None:
    """The median value of `points`, None without any."""
    return _median([p.value for p in points])


def _costs(runs: Sequence[tuple[str, float]], now: str) -> tuple[float, float]:
    """What the runs started within `DAY` and within `WEEK` before `now` cost, each run's age read once (there are many runs)."""
    here, day, week = instant(now), [], []
    for at, cost in runs:
        age = (here - instant(at)).total_seconds()
        if age <= DAY:
            day.append(cost)
        if age <= WEEK:
            week.append(cost)
    return round(sum(day), 6), round(sum(week), 6)


def _median(xs: Sequence[float]) -> float | None:
    xs = sorted(xs)
    if not xs:
        return None
    mid = len(xs) // 2
    return xs[mid] if len(xs) % 2 else (xs[mid - 1] + xs[mid]) / 2


@dataclass(frozen=True)
class Span:
    """A card's phase in a state, as the stays read it: where it began and ended, and how much of it was net (`Split.net`) and how
    much the Director was awaited or the card put aside (`Split.wait`), in seconds."""

    state: str
    start: str
    end: str
    net: int
    wait: int
    active: int = 0  # `Split.active`: read from the runs, so only for the cards the drain asks


SAME_S = 30  # a change of the median under this many seconds is no change


@dataclass(frozen=True)
class Stay:
    """What the entries into one state ended within 30 days: how many (`entries`, `returns` of them into a state the card had been in),
    the median and the p90 of their net time, the median of the 30 days before, the median raw time, the share of the raw time the
    Director was awaited or the card put aside, the state's target and the entries above it, the `net_change_s` of the median to the one
    before and its `change` (`same` under `SAME_S`, else `up` or `down`), and `p90_over`: the p90 is above the target, read on its `Gap`.
    None where nothing draws it."""

    state: str
    entries: int = 0
    returns: int = 0
    net_median: int | None = None
    net_p90: int | None = None
    net_median_before: int | None = None
    raw_median: int | None = None
    wait_share: float | None = None
    target: int | None = None
    over: int | None = None
    net_change_s: int | None = None
    change: str | None = None
    p90_over: bool | None = None


def stays(cards: Sequence[Sequence[Span]], states: Sequence[str], targets: Mapping[str, int], now: str) -> list[Stay]:
    """The stays of `states`, in their order, over the spans of each card (ADR 0078, D11). An entry is a span that a move closed (the
    last span of a card is not one), counted in the window where it ends: [now - 30 d, now) or the 30 days before. A return is an
    entry into a state the card had a span in already, whenever. The net time is the span's, the p90 the nearest rank."""
    since, before = shifted(now, -MONTH), shifted(now, -2 * MONTH)
    found: dict[str, list[tuple[Span, bool, bool]]] = {s: [] for s in states}  # (phase, in the current window, a return)
    for phases in cards:
        seen: set[str] = set()
        for p in phases[:-1]:
            if p.state in found and before <= p.end < now:
                found[p.state].append((p, p.end >= since, p.state in seen))
            seen.add(p.state)
    out = []
    for state in states:
        mine = [(p, r) for p, now_, r in found[state] if now_]
        nets = [p.net for p, _ in mine]
        raws = [round(seconds(p.start, p.end)) for p, _ in mine]
        net, raw = _median(nets), _median(raws)
        earlier = _median([p.net for p, now_, _ in found[state] if not now_])
        limit = targets.get(state)
        p90 = sorted(nets)[math.ceil(0.9 * len(nets)) - 1] if nets else None
        shift = None if net is None or earlier is None else round(net) - round(earlier)
        out.append(
            Stay(
                state=state,
                entries=len(mine),
                returns=sum(r for _, r in mine),
                net_median=None if net is None else round(net),
                net_p90=p90,
                net_median_before=None if earlier is None else round(earlier),
                raw_median=None if raw is None else round(raw),
                wait_share=sum(p.wait for p, _ in mine) / sum(raws) if sum(raws) else None,
                target=limit,
                over=None if limit is None or not nets else sum(n > limit for n in nets),
                net_change_s=shift,
                change=None if shift is None else "same" if abs(shift) < SAME_S else "up" if shift > 0 else "down",
                p90_over=None if limit is None or p90 is None else Gap("stay", state, p90, limit).over,
            )
        )
    return out


@dataclass(frozen=True)
class Drain:
    """What a column that asks for it would take to empty (card 175, ADR 0078 D11): its `cards` standing in it now, its `exits` over the
    30 days before now, the `median` of the active time (`Span.active`) of those passes, the `places` where cards work at once, and
    `seconds`, the cards times the median over the places; None under `DRAIN_MIN` exits (0 for an empty column)."""

    column: str
    cards: int
    exits: int
    places: int = 0
    median: int | None = None
    seconds: int | None = None


DRAIN_MIN = 5


def passages(phases: Sequence[Span], held: set[str], now: str) -> list[int]:
    """The active time of each pass of a card through the states `held`, closed within [now - 30 d, now): a pass is the run of
    consecutive phases in them, closed by a move to a state outside, so the last phase of a card is none."""
    since = shifted(now, -MONTH)
    out, active = [], 0
    for p, after in pairwise(phases):
        if p.state in held:
            active += p.active
            if after.state not in held:
                if since <= p.end < now:
                    out.append(active)
                active = 0
        else:
            active = 0
    return out


def drains(
    cards: Sequence[Sequence[Span]],
    columns: Sequence[tuple[str, Sequence[str]]],
    stock: Mapping[str, int],
    now: str,
    limits: Mapping[str, int] | None = None,
) -> list[Drain]:
    """The drain of each of `columns` (its id and its states), over the spans of each card and the `stock` of cards in each. An exit is
    a pass (`passages`); `limits` gives each column's places at most, 0 or none: no limit. A column with no card is 0 s; under
    `DRAIN_MIN` exits, None; else the cards times the median of the passes' active time, over the places: the least of the cards and
    the limit."""
    out = []
    for column, states in columns:
        spent = [t for phases in cards for t in passages(phases, set(states), now)]
        n, limit = stock.get(column, 0), (limits or {}).get(column, 0)
        places = min(n, limit) if limit else n
        median = _median(spent) if len(spent) >= DRAIN_MIN else None
        seconds = 0 if n == 0 else None if median is None else round(n * median / places)
        out.append(Drain(column, n, len(spent), places, None if median is None else round(median), seconds))
    return out


@dataclass(frozen=True)
class Doing:
    """What a board's cards in progress are doing, as its line counts them (`count`)."""

    awaiting: int = 0
    running: int = 0
    queued: int = 0
    failed: int = 0


def count(activities: Sequence[tuple[str, bool]], paused: bool = False) -> Doing:
    """The cards of a board by what they are doing, from each one's activity word and whether it waits for the Director
    (`model.waits_for_the_director`, which the caller applies): `awaiting` is those, none on a paused board, as `Cards.awaiting` reads
    it; `running` is `running` and `handed`, `queued` is `queued` and `unstarted`, `failed` is a failure that is nobody's but the handler's."""
    words = Counter(w for w, _ in activities)
    mine = sum(1 for _, waits in activities if waits)
    return Doing(
        awaiting=0 if paused else mine,
        running=words["running"] + words["handed"],
        queued=words["queued"] + words["unstarted"],
        failed=sum(1 for w, waits in activities if w == "failed" and not waits),
    )
