"""The usual range of a figure (ADR 0078, D12): the median within three scaled MADs (Hampel) of the values the caller hands over.
The caller chooses the sample (a board's last 30 cards, an agent's window); the rule is this one, and no other file holds it."""

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import median

USUAL_MIN = 8  # the values below which a figure has no usual range yet
HAMPEL = 3 * 1.4826  # three scaled median absolute deviations


@dataclass(frozen=True)
class UsualRange:
    """The usual range of a tracked figure (ADR 0078, card 261): `low` and `high`, None while the history holds fewer than `USUAL_MIN`
    values, and `n` the values it was learned from. A range is not a threshold: it says what is usual, and judges nothing (ADR 0072, D9)."""

    low: float | None
    high: float | None
    n: int


def usual_range(values: Sequence[float]) -> UsualRange:
    """The usual range of all the `values` received; `(None, None, n)` under `USUAL_MIN`."""
    if len(values) < USUAL_MIN:
        return UsualRange(None, None, len(values))
    mid = median(values)
    spread = HAMPEL * median(abs(v - mid) for v in values)
    return UsualRange(mid - spread, mid + spread, len(values))
