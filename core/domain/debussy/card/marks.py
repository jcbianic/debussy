"""marks: where each deposit of a card falls in the thread of its handler, in one place. It touches no file, no process, no ledger: it is
handed the card's artifact groups (`groups`) and the runs of its current handler, and returns the marks (`CardMark`) the conversation tab draws.

    place      a deposit made during a run (from its start to its end, or to now while it goes) is `during` that run; one made between two
               runs is under the `reply` of the last run that ended; one made before the first run, or with no handler, is `lead`. A run
               with no end that does not go (lost) lasts until the next begins
    grouping   the deposits of one type and one version, by one author, at one anchor, are one mark; its files follow the journal
    state      `replaced` when a later version of the type exists, else `current`
    order      the journal's: the place of the mark's first file"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from debussy.card.relations import Run
from debussy.card.views import ArtifactGroup, CardMark, CardMarkFile
from debussy.kernel.clock import instant

LIVE = ("starting", "running")


def _place(at: str, runs: Sequence[Run], now: str) -> tuple[Literal["lead", "during", "reply"], int]:
    when = instant(at)
    last = 0
    for i, r in enumerate(runs):
        start = instant(r.started_at)
        if when < start:
            break
        end = (
            instant(r.ended_at)
            if r.ended_at
            else instant(now)
            if r.status in LIVE
            else instant(runs[i + 1].started_at)
            if i + 1 < len(runs)
            else instant(now)
        )
        if when <= end:
            return "during", r.n
        last = r.n
    return ("reply", last) if last else ("lead", 0)


def marks(groups: Sequence[ArtifactGroup], runs: Sequence[Run], now: str) -> list[CardMark]:
    ordered = sorted(runs, key=lambda r: r.started_at)
    found: dict[tuple[str, int, str, str, int], CardMark] = {}
    for g in groups:
        for t in g.types:
            latest = max((v.n for v in t.versions), default=0)
            for v in t.versions:
                for d in v.deposits:
                    where, n = _place(d.at, ordered, now)
                    key = (t.type, v.n, d.actor, where, n)
                    file = CardMarkFile(id=d.id, name=d.name, pruned=d.pruned)
                    if key in found:
                        found[key].files.append(file)
                        continue
                    found[key] = CardMark(
                        kind="deposit",
                        where=where,
                        run=n,
                        type=t.type,
                        label=t.label,
                        form=t.form,
                        version=v.n,
                        latest=latest,
                        state="replaced" if v.n < latest else "current",
                        at=d.at,
                        actor=d.actor,
                        actor_name=d.actor_name,
                        files=[file],
                    )
    return sorted(found.values(), key=lambda m: m.files[0].id)
