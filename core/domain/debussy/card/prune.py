"""prune: which files of a card's earlier versions can go, and which stay (pure; ADR 0055). Each type of artifact keeps its last version;
the files of the earlier ones are dropped, but a deposit with no file (a link, whatever its type is declared now), a file already gone,
and a deposit the Director commented, which is kept: his comment would be left without what it speaks of.

    droppable(shelves)   the lines of the files to drop and the lines kept for a comment"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from debussy.artifact import FORMS
from debussy.card.views import ArtifactsOfType
from debussy.kernel.caller import is_director


@dataclass(frozen=True)
class Plan:
    """The lines of the journal whose files go (`dropped`), and those an earlier version keeps because the Director commented them."""

    dropped: list[int]
    kept: list[int]


def droppable(shelves: Sequence[ArtifactsOfType]) -> Plan:
    dropped: list[int] = []
    kept: list[int] = []
    for shelf in shelves:
        if FORMS[shelf.form].deposit == "address":
            continue
        for version in shelf.versions[:-1]:
            for d in version.deposits:
                if d.pruned or d.url:  # gone already, or a link: whatever its type is declared now, it has no file
                    continue
                (kept if any(is_director(c.actor) for c in d.comments) else dropped).append(d.id)
    return Plan(dropped, kept)
