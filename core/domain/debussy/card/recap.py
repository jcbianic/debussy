"""recap: what a finished card keeps of itself, as the file its page shows (pure). The archivist writes the words; the figures are
Debussy's, read from the card's timeline and journal, so that a number is a rule of the domain computed once and never a claim of an agent.

    figures(timeline, journal, held, words)   what the card cost and took: cost, time in five parts, runs, artifacts deposited by type
    render(text, figures)        the file: the words as written, then the block `## Chiffres` of the figures
    last(journal)                the last line of a journal that keeps a recap"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from debussy.artifact import Artifact, versions
from debussy.card import journal as j
from debussy.card.views import Timeline
from debussy.journal import Entry
from debussy.kernel.text import duration

FIGURES = "## Chiffres"


def last(journal: Sequence[Entry]) -> Entry | None:
    """The last line of a journal that keeps a recap: a line `recap` with its file (one without is no recap)."""
    return next((e for e in reversed(journal) if e.kind == "recap" and e.data.get("file")), None)


@dataclass(frozen=True)
class Figures:
    """The card's cost in dollars, its time in seconds (the whole, then work, the execution of its jobs, their wait in line, the Director's wait and the system), its runs, and its
    artifacts deposited, a version of a type counted once, by type."""

    cost_usd: float
    total_s: int
    work_s: int
    job_run_s: int
    job_queued_s: int
    wait_s: int
    system_s: int
    runs: int
    artifacts: tuple[tuple[str, int], ...] = ()
    measure: str = ""  # the text of the card's last line `measured`; "": none was taken


def figures(t: Timeline, journal: Sequence[Entry], held: Mapping[int, Artifact], words: j.Words) -> Figures:
    """The figures of a card from its timeline, its journal and what its deposits hold (`held`); its artifacts counted by version, by the
    rule its page shows them with (`artifact.versions`, closed where its decisions say: `words`)."""
    measured = next((e for e in reversed(journal) if e.kind == "measured"), None)
    shelved = versions(held.values(), j.seals(journal, words))
    return Figures(
        cost_usd=t.cost_usd,
        total_s=t.total_s,
        work_s=t.split.work_s,
        job_run_s=t.split.job_run_s,
        job_queued_s=t.split.job_queued_s,
        wait_s=t.split.wait_s,
        system_s=t.split.system_s,
        runs=sum(1 for p in t.phases for r in p.rows if r.kind == "run"),
        artifacts=tuple(sorted((type, len(vs)) for type, vs in shelved.items())),
        measure=measured.text if measured else "",
    )


def render(text: str, f: Figures) -> str:
    """The recap's file: `text` as the archivist wrote it, then the figures, which come last and are Debussy's, whatever the text says."""
    artifacts = ", ".join(f"{type} ({n})" for type, n in f.artifacts) or "aucun"
    cost = f"{f.cost_usd:.2f}".replace(".", ",")
    return (
        f"{text.rstrip()}\n\n{FIGURES}\n\n"
        + f"- coût : {cost} $\n"
        + f"- durée : {duration(f.total_s)}\n"
        + f"- en travail : {duration(f.work_s)} ; exécution des jobs : {duration(f.job_run_s)} ; file des jobs : {duration(f.job_queued_s)}"
        + f" ; en attente du Directeur : {duration(f.wait_s)} ; système : {duration(f.system_s)}\n"
        + f"- runs : {f.runs}\n"
        + f"- artefacts déposés : {artifacts}\n"
        + f"- {f.measure or 'aucune mesure'}\n"
    )
