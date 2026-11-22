"""views: what the extension's routes answer (pure)."""

from __future__ import annotations

from debussy.kernel.views import View


class DayFigure(View):
    day: str
    events: int
    active_ms: int


class ClickedFigure(View):
    el: str
    n: int


class UnnamedFigure(View):
    role: str
    n: int


class BlockFigure(View):
    name: str
    ms: int
    visits: int


class PageFigure(View):
    page: str
    visits: int
    active_ms: int
    depth: float | None
    clicked: list[ClickedFigure]
    unnamed: list[UnnamedFigure]
    blocks: list[BlockFigure]
    unseen: list[str]


class CommandFigure(View):
    id: str
    key: int
    palette: int


class SurfaceFigure(View):
    surface: str
    drafts: int
    active_ms: int
    abandoned: int
    abandoned_pct: int  # the server's rounding, the one the text says
    asked: int
    accepted: int
    files: int


class CountFigure(View):
    value: str
    n: int


class NeverFigure(View):
    file: str
    words: list[str]


class UsageFigures(View):
    """The digest the Markdown is written from, as views: the page draws these and computes nothing."""

    days: int
    first: str  # a UTC day, empty when nothing is traced
    last: str
    events: int
    capped: int
    by_day: list[DayFigure]
    pages: list[PageFigure]
    commands: list[CommandFigure]
    surfaces: list[SurfaceFigure]
    widths: list[CountFigure]
    rails: list[CountFigure]
    langs: list[CountFigure]
    never: list[NeverFigure]


class UsageDigest(View):
    """The digest of the last `days` days, read on demand. `kept` is how many days the trace is kept, `since` the day it begins; `board` the name of the board
    « Analyser » opens its card on, and `why` (empty when it can) what prevents it. `markdown` is the text an agent reads, the only thing joined to the
    card; `figures` the same digest for the page to draw."""

    days: int
    kept: int
    since: str  # the UTC day of the oldest file kept, empty when the trace is
    events: int
    board: str
    why: str
    markdown: str
    figures: UsageFigures


class Analysis(View):
    """What « Analyser » asks: the window and the exact text of the preview the Director saw."""

    days: int
    markdown: str


class Analysed(View):
    card: int
