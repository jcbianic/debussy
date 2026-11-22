"""digest: what the lines of the last days say, in words of the code and numbers only (D2 of ADR 0085), and the Markdown that says it
in French, byte for byte the same for the same lines. Pure: `digest` aggregates days of lines, `markdown` writes it."""

from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from debussy_usage.catalogue import Catalogue
from debussy_usage.views import (
    BlockFigure,
    ClickedFigure,
    CommandFigure,
    CountFigure,
    DayFigure,
    NeverFigure,
    PageFigure,
    SurfaceFigure,
    UnnamedFigure,
    UsageFigures,
)

TOP = 10


@dataclass
class Page:
    page: str
    visits: int = 0
    active_ms: int = 0
    depth: float | None = None  # the median of the depths, none when no visit said one
    clicked: list[tuple[str, int]] = field(default_factory=list)  # the most clicked words, TOP at most
    unnamed: dict[str, int] = field(default_factory=dict)  # clicks on no word, by role: what would need a name
    blocks: list[tuple[str, int, int]] = field(default_factory=list)  # folds seen: name, ms, visits
    unseen: list[str] = field(default_factory=list)  # folds present and never seen


@dataclass
class Surface:
    surface: str
    drafts: int = 0
    active_ms: int = 0
    abandoned: int = 0
    asked: int = 0
    accepted: int = 0
    files: int = 0

    @property
    def abandoned_pct(self) -> int:
        return round(100 * self.abandoned / self.drafts) if self.drafts else 0


@dataclass
class Day:
    day: str  # the UTC day, ISO
    events: int = 0
    active_ms: int = 0


@dataclass
class Digest:
    days: int
    first: date | None = None
    last: date | None = None
    events: int = 0
    capped: int = 0  # days on which the cap was reached
    by_day: list[Day] = field(default_factory=list)  # every day of the window, empty ones included
    pages: list[Page] = field(default_factory=list)
    commands: list[tuple[str, int, int]] = field(default_factory=list)  # id, by key, by palette
    surfaces: list[Surface] = field(default_factory=list)
    widths: dict[str, int] = field(default_factory=dict)
    rails: dict[str, int] = field(default_factory=dict)
    langs: dict[str, int] = field(default_factory=dict)
    never: dict[str, list[str]] = field(default_factory=dict)  # source file: interactive words never clicked


def source(path: str) -> str:
    """A source file as the console's folder names it: no machine's path."""
    return path.rsplit("/console/", 1)[1] if "/console/" in path else path.rsplit("/", 1)[-1]


def _ranked(counts: Mapping[str, int]) -> list[tuple[str, int]]:
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))


def _page(name: str, lines: Sequence[dict[str, Any]]) -> Page:
    visits = [v for v in lines if v["type"] == "visit"]
    depths = [v["depth"] for v in visits if v.get("depth") is not None]
    clicks = [c for c in lines if c["type"] == "click"]
    named = Counter(c["el"] for c in clicks if c["el"] is not None)
    seen_ms: Counter[str] = Counter()
    seen_visits: Counter[str] = Counter()
    present: set[str] = set()
    for v in visits:
        for block, ms in v.get("blocks", {}).items():
            present.add(block)
            if ms > 0:
                seen_ms[block] += ms
                seen_visits[block] += 1
    return Page(
        page=name,
        visits=len(visits),
        active_ms=sum(v["active_ms"] for v in visits),
        depth=statistics.median(depths) if depths else None,
        clicked=_ranked(named)[:TOP],
        unnamed=dict(_ranked(Counter(c["role"] for c in clicks if c["el"] is None))),
        blocks=[(b, seen_ms[b], seen_visits[b]) for b, _ in _ranked(seen_ms)],
        unseen=sorted(present - set(seen_ms)),
    )


def digest(
    days_of_lines: Iterable[tuple[date, Sequence[dict[str, Any]]]], catalogue: Catalogue, days: int, today: date | None = None
) -> Digest:
    """The aggregates of the days given, in order, against the console's catalogue (what could have been clicked); `by_day` runs to
    `today` (the last day read when none)."""
    out = Digest(days=days)
    per_day: dict[date, Day] = {}
    by_page: dict[str, list[dict[str, Any]]] = defaultdict(list)
    commands: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    surfaces: dict[str, Surface] = {}
    widths: Counter[str] = Counter()
    rails: Counter[str] = Counter()
    langs: Counter[str] = Counter()
    clicked: set[str] = set()
    for day, lines in days_of_lines:
        out.first, out.last = out.first or day, day
        out.events += len(lines)
        out.capped += any(line["type"] == "capped" for line in lines)
        per_day[day] = Day(
            day.isoformat(),
            events=sum(line["type"] != "capped" for line in lines),
            active_ms=sum(line["active_ms"] for line in lines if line["type"] == "visit"),
        )
        for line in lines:
            kind = line["type"]
            if kind == "capped":
                out.events -= 1
                continue
            by_page[line["page"]].append(line)
            if kind == "click" and line["el"] is not None:
                clicked.add(line["el"])
            elif kind == "visit":
                widths[line["width"]] += 1
                rails[line["rail"]] += 1
                langs[line["lang"]] += 1
            elif kind == "command":
                commands[line["id"]][line["via"] == "palette"] += 1
            elif kind == "draft":
                s = surfaces.setdefault(line["surface"], Surface(line["surface"]))
                s.drafts += 1
                s.active_ms += line["active_ms"]
                s.abandoned += line["outcome"] == "abandoned"
                s.asked += line["reword"] in ("asked", "accepted")
                s.accepted += line["reword"] == "accepted"
                s.files += line["files"]
    end = today or out.last
    if end:
        start = min([end - timedelta(days=days - 1), *per_day])
        every = [start + timedelta(days=n) for n in range((end - start).days + 1)]
        out.by_day = [per_day.get(day) or Day(day.isoformat()) for day in every]
    out.pages = [_page(name, by_page[name]) for name in sorted(by_page)]
    out.commands = [(c, k, p) for c, (k, p) in sorted(commands.items(), key=lambda kv: (-sum(kv[1]), kv[0]))]
    out.surfaces = [surfaces[s] for s in sorted(surfaces, key=lambda s: (-surfaces[s].drafts, s))]
    out.widths, out.rails, out.langs = dict(_ranked(widths)), dict(_ranked(rails)), dict(_ranked(langs))
    never: dict[str, list[str]] = defaultdict(list)
    for word, element in sorted(catalogue.elements.items()):
        if element.interactive and word not in clicked:
            for f in element.files:
                never[source(f)].append(word)
    out.never = {f: never[f] for f in sorted(never)}
    return out


def _s(ms: int) -> str:
    return f"{ms / 1000:.0f} s" if ms < 60_000 else f"{ms / 60_000:.1f} min"


def _counts(counts: Mapping[str, int]) -> str:
    return ", ".join(f"{k} {n}" for k, n in counts.items())


def markdown(d: Digest) -> str:
    """The digest as a Markdown page in French: the same bytes for the same digest."""
    if not d.events:
        return f"# Usage de la console sur {d.days} jours\n\nAucun événement n'a été tracé sur la période.\n"
    out = [f"# Usage de la console sur {d.days} jours", "", f"Période (UTC) : du {d.first} au {d.last}. {d.events} événements."]
    if d.capped:
        out.append(f"Le plafond du jour a été atteint sur {d.capped} jour(s) : les chiffres de ces jours sont des minorants.")
    out += ["", "## Pages", ""]
    for p in d.pages:
        depth = "" if p.depth is None else f", profondeur médiane {p.depth:g}/10"
        out += [f"### {p.page}", "", f"{p.visits} visites, {_s(p.active_ms)} de temps actif{depth}.", ""]
        if p.clicked:
            out.append("Éléments les plus cliqués : " + ", ".join(f"{w} ({n})" for w, n in p.clicked) + ".")
        if p.unnamed:
            out.append("Clics sur un élément sans nom, par rôle : " + _counts(p.unnamed) + ".")
        if p.blocks:
            out.append("Blocs vus (temps, visites) : " + ", ".join(f"{b} ({_s(ms)}, {v})" for b, ms, v in p.blocks) + ".")
        if p.unseen:
            out.append("Blocs jamais vus : " + ", ".join(p.unseen) + ".")
        out.append("")
    out += ["## Par jour", ""] + [f"- {x.day} : {x.events} événements, {_s(x.active_ms)} actif" for x in d.by_day] + [""]
    if d.commands:
        out += ["## Commandes (touche, palette)", ""] + [f"- {c} : {k} touche, {p} palette" for c, k, p in d.commands] + [""]
    if d.surfaces:
        out += ["## Rédactions par surface", ""]
        for s in d.surfaces:
            out.append(
                f"- {s.surface} : {s.drafts} rédactions, {_s(s.active_ms)} actif, {s.abandoned_pct} % abandonnées, "
                f"{s.asked} reformulations demandées, {s.accepted} acceptées, {s.files} fichiers joints"
            )
        out.append("")
    if d.widths:
        out += ["## Contexte", "", f"Largeur : {_counts(d.widths)}.", f"Rail : {_counts(d.rails)}.", f"Langue : {_counts(d.langs)}.", ""]
    if d.never:
        out += ["## Jamais cliqués, par fichier source", ""] + [f"- {f} : {', '.join(words)}" for f, words in d.never.items()] + [""]
    return "\n".join(out)


def _counted(counts: Mapping[str, int]) -> list[CountFigure]:
    return [CountFigure(value=k, n=n) for k, n in counts.items()]


def figures(d: Digest) -> UsageFigures:
    """The digest as views: what `markdown` says, for the page to draw. Nothing is computed here that the text does not say."""
    return UsageFigures(
        days=d.days,
        first=str(d.first or ""),
        last=str(d.last or ""),
        events=d.events,
        capped=d.capped,
        by_day=[DayFigure(day=x.day, events=x.events, active_ms=x.active_ms) for x in d.by_day],
        pages=[
            PageFigure(
                page=p.page,
                visits=p.visits,
                active_ms=p.active_ms,
                depth=p.depth,
                clicked=[ClickedFigure(el=el, n=n) for el, n in p.clicked],
                unnamed=[UnnamedFigure(role=r, n=n) for r, n in p.unnamed.items()],
                blocks=[BlockFigure(name=b, ms=ms, visits=v) for b, ms, v in p.blocks],
                unseen=p.unseen,
            )
            for p in d.pages
        ],
        commands=[CommandFigure(id=c, key=k, palette=p) for c, k, p in d.commands],
        surfaces=[
            SurfaceFigure(
                surface=s.surface,
                drafts=s.drafts,
                active_ms=s.active_ms,
                abandoned=s.abandoned,
                abandoned_pct=s.abandoned_pct,
                asked=s.asked,
                accepted=s.accepted,
                files=s.files,
            )
            for s in d.surfaces
        ],
        widths=_counted(d.widths),
        rails=_counted(d.rails),
        langs=_counted(d.langs),
        never=[NeverFigure(file=f, words=w) for f, w in d.never.items()],
    )
