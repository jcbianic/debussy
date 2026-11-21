"""stats: what a board has cost and delivered, pure. `tally` reads its cards (each as `Seen`), the runs of their sessions and the
clock's now, and says the figures a board's rail shows; a figure with nothing to be drawn from is None, not zero.

Windows are fixed: the cost over `DAY` and `WEEK` before now, the delivery and the failure rate over `MONTH`."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from debussy.kernel.clock import seconds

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
    return Tally(
        cost_24h=_cost(runs, now, DAY),
        cost_7d=_cost(runs, now, WEEK),
        cost=round(sum(cost for _, cost in runs), 6),
        budget_per_card=round(sum(c.cost for c in ended) / len(ended), 6) if ended else None,
        delivery_median=None if median is None else round(median),
        failure_rate=sum(c.outcome == "failure" for c in recent) / len(recent) if recent else None,
        delivered=sum(c.outcome == "success" for c in ended),
        failed=sum(c.outcome == "failure" for c in ended),
        running=len(cards) - len(ended),
    )


@dataclass(frozen=True)
class Figures:
    """What the cards of one type ended within 30 days: how many, the median cost (successes and failures) and the median seconds
    from birth to success (None: no success)."""

    cards: int
    cost_median: float | None
    lead_median: int | None


def by_type(cards: Sequence[Seen], now: str) -> dict[str, Figures]:
    """The figures of each type of `cards` that has a card ended within 30 days of `now`; the lead is read as `tally`'s delivery."""
    recent = [c for c in cards if c.outcome and seconds(c.ended, now) <= MONTH]
    out: dict[str, Figures] = {}
    for t in dict.fromkeys(c.type for c in recent):
        mine = [c for c in recent if c.type == t]
        cost = _median([c.cost for c in mine])
        lead = _median([round(seconds(c.born, c.ended)) for c in mine if c.outcome == "success"])
        out[t] = Figures(len(mine), None if cost is None else round(cost, 6), None if lead is None else round(lead))
    return out


def _cost(runs: Sequence[tuple[str, float]], now: str, window: int) -> float:
    return round(sum(cost for at, cost in runs if seconds(at, now) <= window), 6)


def _median(xs: Sequence[float]) -> float | None:
    xs = sorted(xs)
    if not xs:
        return None
    mid = len(xs) // 2
    return xs[mid] if len(xs) % 2 else (xs[mid - 1] + xs[mid]) / 2
