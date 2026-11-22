"""views: what the extension's routes answer (pure)."""

from __future__ import annotations

from debussy.kernel.views import View


class UsageDigest(View):
    """The digest of the last `days` days, read on demand. `kept` is how many days the trace is kept, `since` the day it begins; `board` the name of the board
    « Analyser » writes to, and `why` (empty when it can) what prevents it."""

    days: int
    kept: int
    since: str  # the UTC day of the oldest file kept, empty when the trace is
    events: int
    board: str
    why: str
    markdown: str


class Analysis(View):
    """What « Analyser » asks: the window and the exact text of the preview the Director saw."""

    days: int
    markdown: str


class Analysed(View):
    card: int
