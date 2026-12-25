"""digest: what the lines of the last days say, in words of the code and numbers only (D2 of ADR 0086), and the Markdown that says it
in French, byte for byte the same for the same lines. Pure: `tally` adds up the lines of a day, `digest` the days, `markdown` writes it."""

from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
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
Counts = defaultdict[tuple[str, str], Counter[Any]]  # by what is counted and where: `counts["clicked", page][word]`


@dataclass
class Tally:
    """What the lines of a day add up to. Days add up in their turn, so a day that is over is read once."""

    events: int = 0
    active_ms: int = 0
    capped: bool = False
    counts: Counts = field(default_factory=lambda: defaultdict(Counter))


@dataclass
class Page:
    page: str
    visits: int = 0
    active_ms: int = 0
    depth: float | None = None  # the median of the depths, none when no visit said one
    clicked: list[tuple[str, int]] = field(default_factory=list)
    unnamed: dict[str, int] = field(default_factory=dict)  # clicks on no word, by role: what would need a name
    blocks: list[tuple[str, int, int]] = field(default_factory=list)  # folds seen: name, ms, visits
    unseen: list[str] = field(default_factory=list)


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
    capped: int = 0
    by_day: list[Day] = field(default_factory=list)
    pages: list[Page] = field(default_factory=list)
    commands: list[tuple[str, int, int]] = field(default_factory=list)  # id, by key, by palette
    surfaces: list[Surface] = field(default_factory=list)
    widths: dict[str, int] = field(default_factory=dict)
    rails: dict[str, int] = field(default_factory=dict)
    langs: dict[str, int] = field(default_factory=dict)
    never: dict[str, list[str]] = field(default_factory=dict)


def source(path: str) -> str:
    """A source file as the console's folder names it: no machine's path."""
    return path.rsplit("/console/", 1)[1] if "/console/" in path else path.rsplit("/", 1)[-1]


def _ranked(counts: Mapping[str, int]) -> list[tuple[str, int]]:
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))


def tally(lines: Iterable[dict[str, Any]]) -> Tally:
    """The lines of a day, added up in one pass, whatever their order."""
    out = Tally()
    counts = out.counts
    for line in lines:
        kind = line["type"]
        if kind == "capped":
            out.capped = True
            continue
        out.events += 1
        name = line["page"]
        page = counts["page", name]
        page[kind] += 1
        if kind == "click":
            if line["el"] is not None:
                counts["clicked", name][line["el"]] += 1
            else:
                counts["unnamed", name][line["role"]] += 1
        elif kind == "visit":
            out.active_ms += line["active_ms"]
            page["active_ms"] += line["active_ms"]
            if line.get("depth") is not None:
                counts["depth", name][line["depth"]] += 1
            for block, ms in line.get("blocks", {}).items():
                counts["block", name][block] += ms  # 0 for a fold that was there and not seen
                counts["seen", name][block] += ms > 0
            for what in ("width", "rail", "lang"):
                counts["context", what][line[what]] += 1
        elif kind == "command":
            counts["command", line["id"]][line["via"]] += 1
        elif kind == "draft":
            surface = counts["surface", line["surface"]]  # by the name of a `Surface`'s field
            surface["drafts"] += 1
            surface["active_ms"] += line["active_ms"]
            surface["abandoned"] += line["outcome"] == "abandoned"
            surface["asked"] += line["reword"] in ("asked", "accepted")
            surface["accepted"] += line["reword"] == "accepted"
            surface["files"] += line["files"]
    return out


def _page(name: str, counts: Counts) -> Page:
    page, depths, blocks = counts["page", name], counts["depth", name], counts["block", name]
    return Page(
        page=name,
        visits=page["visit"],
        active_ms=page["active_ms"],
        depth=statistics.median(depths.elements()) if depths else None,
        clicked=_ranked(counts["clicked", name])[:TOP],
        unnamed=dict(_ranked(counts["unnamed", name])),
        blocks=[(b, ms, counts["seen", name][b]) for b, ms in _ranked(blocks) if ms],
        unseen=sorted(b for b, ms in blocks.items() if not ms),
    )


def digest(tallies: Iterable[tuple[date, Tally]], catalogue: Catalogue, days: int, today: date | None = None) -> Digest:
    """The days given, in order, added up and set against the console's catalogue (what could have been clicked); `by_day` runs to
    `today` (the last day read when none)."""
    per_day = dict(tallies)
    counts: Counts = defaultdict(Counter)
    for t in per_day.values():
        for what, n in t.counts.items():
            counts[what].update(n)

    def names(what: str) -> list[str]:
        return sorted(name for kind, name in counts if kind == what)

    out = Digest(days=days, events=sum(t.events for t in per_day.values()), capped=sum(t.capped for t in per_day.values()))
    out.first, out.last = next(iter(per_day), None), next(reversed(per_day), None)
    if end := today or out.last:
        start = min([end - timedelta(days=days - 1), *per_day])
        for day in (start + timedelta(days=n) for n in range((end - start).days + 1)):
            t = per_day.get(day, Tally())
            out.by_day.append(Day(day.isoformat(), events=t.events, active_ms=t.active_ms))
    out.pages = [_page(name, counts) for name in names("page")]
    commands = [(c, counts["command", c]["key"], counts["command", c]["palette"]) for c in names("command")]
    out.commands = sorted(commands, key=lambda c: -(c[1] + c[2]))
    out.surfaces = sorted((Surface(s, **counts["surface", s]) for s in names("surface")), key=lambda s: -s.drafts)
    out.widths, out.rails, out.langs = (dict(_ranked(counts["context", what])) for what in ("width", "rail", "lang"))
    clicked = {word for (what, _), words in counts.items() if what == "clicked" for word in words}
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
