"""release_publication: which gates a merged release crossed since the last look, and what is said when it is live.

The gates are `release_model.GATES_ALL` (merged, packages, published, live), the ones followed come from `release_model.gate_state`. This is
the rule of one pass over one release's archive: GitHub's release of the tag (its draft, when the packages were pushed; its publication), and the
notes page (`data-version="<x.y.z>"`) are inputs, the instant is a parameter. Reading them (gh, the page, the files) is the caller's.

An archive written before the `gates` field gets merged/packages/published from GitHub on the first pass, never `live` (`gates_backfilled`: the
instant of a reading is not the one the page changed). `gates_checked` is the last reading that found the next gate still closed; an unreadable page
leaves it, and `live`, as they were.

Public interface: cross, announcement, gap. The constant GATES_FR is exported for the callers that still name the gates in French.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from guildery.domain.moment import PARIS, parse, z
from guildery.domain.release_model import gate_state

GATES_FR = {"merged": "mergée dans main", "packages": "paquets poussés (brouillon de release)", "published": "publiée", "live": "en ligne"}


@dataclass(frozen=True)
class Crossed:
    record: dict                                     # the archive as it must now be written
    gates: tuple[tuple[str, str, int], ...] = ()     # (gate, instant, minutes after the merge) of each gate crossed by this pass


def gap(s: float) -> str:
    """A duration as the page writes it: « 40 min », « 3 h 22 »."""
    m = max(0, round(s / 60))
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02d}"


def cross(pipeline, version: str, rec: dict, release: dict, now: datetime, page: Callable[[], str | None]) -> Crossed:
    """One release's archive (`version`, the name of its file) after a look at its GitHub release (`release`, {} when there is none) and, only when the packages and the
    publication are behind it and the page is the last gate open, at the notes page (`page()`: its HTML, None when unreadable)."""
    mm = rec["merged_main"]
    gates = gate_state(pipeline, rec).gates
    backfill = rec.get("gates") is None
    g, crossed, checked = dict(rec.get("gates") or {"merged": mm["merged"]}), [], True
    if "packages" in gates and release.get("created_at") and not g.get("packages"):
        g["packages"] = release["created_at"]
        crossed.append("packages")
    if "published" in gates and release.get("published_at") and not release.get("draft") and not g.get("published"):
        g["published"] = release["published_at"]
        crossed.append("published")
    if ("live" in gates and (g.get("published") or "published" not in gates) and not g.get("live")
            and not (backfill or rec.get("gates_backfilled"))):
        html = page()
        if html is None:
            checked = False
        elif f'data-version="{version}"' in html:
            g["live"] = z(now)
            crossed.append("live")
    out = dict(rec, gates=g)
    if backfill:
        out["gates_backfilled"] = z(now)
    if checked:
        out["gates_checked"] = z(now)
    merged = parse(mm["merged"])
    return Crossed(out, tuple((k, g[k], round((parse(g[k]) - merged).total_seconds() / 60)) for k in crossed))


def announcement(version: str, rec: dict, gates: tuple[str, ...], url: str) -> str:
    """The gates' times of a release now live (`rec`: its archive, `gates` the ones followed), as the message the console posts."""
    g, mm = rec["gates"], rec["merged_main"]
    lines, prev = [], None
    for k in (k for k in gates if g.get(k)):
        at = parse(g[k])
        after = "" if prev is None else f", {gap((at - prev).total_seconds())} après"
        lines.append(f"- {GATES_FR[k]} : {at.astimezone(PARIS).strftime('%d/%m %H:%M')}{after}"
                     + (f" (#{mm['number']})" if k == "merged" else " (à 10 min près)" if k == "live" else ""))
        prev = at
    return (f"Release {version} en ligne : {url} la montre. "
            f"De la merge à la page, {gap((parse(g['live']) - parse(g['merged'])).total_seconds())}.\n\n" + "\n".join(lines))
