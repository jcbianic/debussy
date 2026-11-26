"""branches: on what the diff of a card is read, repository by repository, pure (ADR 0099). The one place that says which head and which
base a clone is asked for, and what a read that found less than that says.

    wanted(card, clones, declared)   the `Want` of each clone `(repository, default, path)`: the head and base the card declares for it,
                           by exact name, else the head `card-<n>` by prefix against the remote's default branch
    said(want, read)       the `DiffSource` of a clone read: what was compared, what is missing and where it was looked for"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from debussy.card import model as d
from debussy.card.views import DiffSource
from debussy.git import BranchChanges, Ref

Source = Literal["declared", "pull", "default"]
_STRENGTH: tuple[Source, ...] = ("declared", "pull", "default")  # the strongest first


@dataclass(frozen=True)
class Want:
    repository: str  # the repository's id, empty when the board declares none
    prefix: str  # what leads its files' paths: empty for the default repository's
    clone: str
    head: Ref
    base: Ref
    head_from: Source
    base_from: Source


def wanted(
    card: int, clones: Sequence[tuple[str, bool, str]], declared: Mapping[str, tuple[str, str]] | None = None
) -> list[Want]:
    """What to ask of each clone `(repository id, whether it is the default one, its path)`, in the order given. For each field the
    strongest source wins: the card's declaration of the repository (`declared`: its id to `(head, base)`, an empty base undeclared),
    which is looked for by its exact name, else the default."""
    out = []
    for repo, default, path in clones:
        head, base = (declared or {}).get(repo, ("", ""))
        out.append(
            Want(
                repo,
                "" if default else repo,
                path,
                Ref(head) if head else Ref(d.branch(card), prefix=True),
                Ref(base) if base else Ref(),
                "declared" if head else "default",
                "declared" if base else "default",
            )
        )
    return out


def said(w: Want, read: BranchChanges) -> DiffSource:
    """What the clone was read on. Several refs missing: one is named, the clone, then the base, then the head."""
    missing: Literal["", "clone", "base", "head"] = ""
    from_: Literal["", "declared", "pull", "default"] = ""
    looked: list[str] = []
    if not read.answered:
        missing, looked = "clone", [w.clone]
    elif not read.base.name:
        missing, from_, looked = "base", w.base_from, list(read.base.looked)
    elif not read.head.name:
        missing, from_, looked = "head", w.head_from, list(read.head.looked)
    return DiffSource(
        repository=w.repository,
        clone=w.clone,
        head=read.head.name or w.head.name,
        base=read.base.name or w.base.name or "origin/HEAD",
        source=min(w.head_from, w.base_from, key=_STRENGTH.index),
        missing=missing,
        missing_from=from_,
        looked=looked,
        files=len(read.files),
        added=sum(f.added for f in read.files),
        removed=sum(f.removed for f in read.files),
    )
