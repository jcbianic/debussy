"""branches: on what the diff of a card is read, repository by repository, pure (ADR 0103). The one place that says which head and which
base a clone is asked for, and what a read that found less than that says.

    pulls_of(urls, repositories)  the pull request each repository is tied to, from the addresses deposited (the last wins)
    numbers_in(urls, repository)  the numbers of the pull requests of one repository the addresses hold, in order
    wanted(card, clones, declared, pulls, parent)   the `Want` of each clone `(repository, default, path, name)`: the head and base the card
                           declares for it, else those of its pull request, by exact name; else, for the base, its parent card's declared
                           head (ADR 0109); else the head `card-<n>` by prefix against the default branch
    said(want, read, copied)  the `DiffSource` of a clone read (its id and its GitHub name): what was compared, what is missing and where it was looked for; read on the
                           seat's copy of `copied` (`owner/name`) when it is not empty: that name is what is shown, never `stale`"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from debussy.card import model as d
from debussy.card.views import DiffSource
from debussy.git import BranchChanges, Pull, Ref, pulled

Source = Literal["declared", "pull", "parent", "default"]
_STRENGTH: tuple[Source, ...] = ("declared", "pull", "parent", "default")  # the strongest first


@dataclass(frozen=True)
class Want:
    repository: str  # the repository's id, empty when the board declares none
    name: str  # its GitHub name, `owner/name`, empty when the instance has no repository
    prefix: str  # what leads its files' paths: empty for the default repository's
    clone: str
    head: Ref
    base: Ref
    head_from: Source
    base_from: Source
    pull: str = ""  # the address of the pull request deposited for this repository, which gave a field or should have
    pull_state: str = ""  # what GitHub said of it (open, merged, closed); empty: nothing


def pulls_of(urls: Sequence[str], repositories: Mapping[str, str]) -> dict[str, str]:
    """The pull request each repository is tied to: `urls` oldest first, `repositories` its id to its GitHub name (`owner/name`); a
    pull request is the repository's whose name its address says, and the last one deposited wins."""
    by_name = {name.casefold(): repo for repo, name in repositories.items() if name}
    out: dict[str, str] = {}
    for url in urls:
        if (p := pulled(url)) and p[0] in by_name:
            out[by_name[p[0]]] = url
    return out


def numbers_in(urls: Sequence[str], repository: str) -> list[int]:
    """The numbers of the pull requests of `repository` (`owner/name`) that `urls` hold, in the order given."""
    return [p[1] for url in urls if (p := pulled(url)) and p[0] == repository.casefold()]


def wanted(
    card: int,
    clones: Sequence[tuple[str, bool, str, str]],
    declared: Mapping[str, tuple[str, str]] | None = None,
    pulls: Mapping[str, tuple[str, Pull | None]] | None = None,
    parent: Mapping[str, tuple[str, str]] | None = None,
) -> list[Want]:
    """What to ask of each clone `(repository id, whether it is the default one, its path, its GitHub name)`, in the order given. For each field the
    strongest source wins: the card's declaration of the repository (`declared`: its id to `(head, base)`, an empty base undeclared),
    else the pull request deposited for it (`pulls`: its id to the address and what GitHub said, None when it could not), each looked
    for by its exact name; else the default."""
    out = []
    for repo, default, path, name in clones:
        head, base = (declared or {}).get(repo, ("", ""))
        url, p = (pulls or {}).get(repo, ("", None))
        lent = (parent or {}).get(repo, ("", ""))[0]
        head_from: Source = "declared" if head else "pull" if p and p.head else "default"
        base_from: Source = "declared" if base else "pull" if p and p.base else "parent" if lent else "default"
        head, base = head or (p.head if p else ""), base or (p.base if p else "") or lent
        out.append(
            Want(
                repository=repo,
                name=name,
                prefix="" if default else repo,
                clone=path,
                head=Ref(head) if head else Ref(d.branch(card), prefix=True),
                base=Ref(base) if base else Ref(),
                head_from=head_from,
                base_from=base_from,
                pull=url,
                pull_state=p.state if p else "",
            )
        )
    return out


def said(w: Want, read: BranchChanges, copied: str = "", fresh: bool = False) -> DiffSource:
    """What the clone was read on, or the copy of the seat when `copied` names it. Several refs missing: one is named, the clone (the
    copy), then the base, then the head. A clone or a copy is fetched by the core at most once a minute before it is read (`fresh`: it worked): `stale` is a base read on
    `origin/` when it did not, `fetched_at` says the age of the last fetch."""
    missing: Literal["", "clone", "base", "head"] = ""
    from_: Literal["", "declared", "pull", "parent", "default"] = ""
    looked: list[str] = []
    if not read.answered:
        missing, looked = "clone", [copied or w.clone]
    elif not read.base.name:
        missing, from_, looked = "base", w.base_from, list(read.base.looked)
    elif not read.head.name:
        missing, from_, looked = "head", w.head_from, list(read.head.looked)
    return DiffSource(
        repository=w.repository,
        repository_name=w.name,
        clone=copied or w.clone,
        head=read.head.name or w.head.name,
        base=read.base.name or w.base.name or "origin/HEAD",
        source=min(w.head_from, w.base_from, key=_STRENGTH.index),
        missing=missing,
        missing_from=from_,
        looked=looked,
        files=len(read.files),
        added=sum(f.added for f in read.files),
        removed=sum(f.removed for f in read.files),
        pull=(pulled(w.pull) or ("", 0))[1],
        pull_url=w.pull,
        pull_state=w.pull_state,
        stale=not fresh and read.base.remote and w.base_from != "default",
        copied=bool(copied),
        fetched_at=read.fetched_at,
    )
