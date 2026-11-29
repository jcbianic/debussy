"""period: the periods a history of samples is read over, shared by every brick that keeps one (the machine's, the quota's) and owned by
none. A pass keeps a sample per **slot** of `STEP` seconds and drops those older than `KEEP_S`; a history is read over a **period**
(`PERIODS`), the `SPAN_S` seconds before now, a point per bucket of `BUCKET_S` seconds. What a sample holds, and what a bucket makes of
its samples (their mean, the newest), is its brick's.

    checked_period("7d")        the period, or an invalid request that names those there are
    slot(at)                    the slot of STEP seconds a stamp falls in; `slot(at, BUCKET_S[period])`: its bucket of a period"""

from __future__ import annotations

from typing import Literal

from debussy.kernel.clock import instant
from debussy.kernel.errors import invalid

type Period = Literal["24h", "7d", "30d"]

PERIODS: tuple[Period, ...] = ("24h", "7d", "30d")
STEP = 300  # seconds: a pass keeps one sample per slot of STEP seconds
KEEP_S = 31 * 86400  # a sample older is dropped
SPAN_S: dict[Period, int] = {"24h": 86400, "7d": 7 * 86400, "30d": 30 * 86400}
BUCKET_S: dict[Period, int] = {"24h": STEP, "7d": 1800, "30d": 3600}  # seconds a point of the period gathers


def checked_period(period: str) -> Period:
    for p in PERIODS:
        if p == period:
            return p
    raise invalid("PERIOD", f"période inconnue : {period} (attendu : {', '.join(PERIODS)})")


def slot(at: str, width: int = STEP) -> int:
    """The slot of `width` seconds the stamp `at` falls in."""
    return int(instant(at).timestamp()) // width
