"""branches: on what the diff of a card is read, repository by repository, pure (ADR 0103). The one place that says which head and which
base a clone is asked for, and what a read that found less than that says.

    pulls_of(deposits, repositories)  every pull request of each repository, `(artifact, address)` in deposit order, one per address (card 319)
    pull_named(deposits, repositories, n)  the artifact a `pull` names, the last deposit of its address; 0 when it is no pull request of a repository
    numbers_in(urls, repository)  the numbers of the pull requests of one repository the addresses hold, in order
    wanted(card, clones, declared, pulls, parent, chosen)   the `Want` of each clone `(repository, default, path, name)`: the pull request the Director
                           chose, else the head and base the card declares for it, else those of its pull request (the last, by exact name); else, for the base, its parent card's declared
                           head (ADR 0109); else the head `card-<n>` by prefix against the default branch
    said(want, read, copied)  the `DiffSource` of a clone read (its id and its GitHub name): what was compared, what is missing and where it was looked for; read on the
                           seat's copy of `copied` (`owner/name`) when it is not empty: that name is what is shown, never `stale`"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from debussy.card import model as d
from debussy.card.views import DiffPull, DiffSource, MergeView, PublishView
from debussy.git import BranchChanges, Pull, Ref, pulled
from debussy.journal import Entry
from debussy.kernel.caller import key, shown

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
    artifact: int = 0  # the deposit of the pull request read, 0 when none
    pull_title: str = ""  # what GitHub said of it: its title and its base branch, empty when it said nothing
    pull_base: str = ""
    chosen: bool = False  # read on a pull request the Director chose, not on the last one
    options: tuple[
        tuple[int, str, Pull | None], ...
    ] = ()  # every pull request of the repository, `(artifact, address, what GitHub said)`, when it has two or more


def pulls_of(deposits: Sequence[tuple[int, str]], repositories: Mapping[str, str]) -> dict[str, list[tuple[int, str]]]:
    """Every pull request of each repository: `deposits` `(artifact, address)` oldest first, `repositories` its id to its GitHub name (`owner/name`);
    a pull request is the repository's whose name its address says, one per address, at the place of its last deposit, in deposit order."""
    by_name = {name.casefold(): repo for repo, name in repositories.items() if name}
    last = {url: n for n, url in deposits}  # the last deposit of each address
    out: dict[str, list[tuple[int, str]]] = {}
    for n, url in deposits:
        if (p := pulled(url)) and p[0] in by_name and last[url] == n:
            out.setdefault(by_name[p[0]], []).append((n, url))
    return out


def pull_named(deposits: Sequence[tuple[int, str]], repositories: Mapping[str, str], n: int) -> int:
    """The artifact the `pull` `n` names: the last deposit of the address `n` holds, so an older deposit names the same pull request; 0 when `n`
    is no deposit of a pull request of one of `repositories`."""
    url = next((u for m, u in deposits if m == n), "")
    return next((m for pulls in pulls_of(deposits, repositories).values() for m, u in pulls if u == url), 0) if url else 0


def numbers_in(urls: Sequence[str], repository: str) -> list[int]:
    """The numbers of the pull requests of `repository` (`owner/name`) that `urls` hold, in the order given."""
    return [p[1] for url in urls if (p := pulled(url)) and p[0] == repository.casefold()]


def wanted(
    card: int,
    clones: Sequence[tuple[str, bool, str, str]],
    declared: Mapping[str, tuple[str, str]] | None = None,
    pulls: Mapping[str, Sequence[tuple[int, str, Pull | None]]] | None = None,
    parent: Mapping[str, tuple[str, str]] | None = None,
    chosen: int = 0,
) -> list[Want]:
    """What to ask of each clone `(repository id, whether it is the default one, its path, its GitHub name)`, in the order given. For each field the
    strongest source wins: the card's declaration of the repository (`declared`: its id to `(head, base)`, an empty base undeclared),
    else the pull request deposited for it (`pulls`: its id to the address and what GitHub said, None when it could not), each looked
    for by its exact name; else the default."""
    out = []
    for repo, default, path, name in clones:
        head, base = (declared or {}).get(repo, ("", ""))
        every = list((pulls or {}).get(repo, ()))
        found = next((x for x in every if chosen and x[0] == chosen), None)
        # a pull request GitHub could not read is not read: the default read stands; the last one is chosen only against a declaration (else it is the default)
        picked = bool(found and found[2] and found[2].head and (found is not every[-1] or head or base))
        art, url, p = found if picked and found else every[-1] if every else (0, "", None)
        if picked:
            head, base = "", ""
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
                pull_title=p.title if p else "",
                pull_base=p.base if p else "",
                artifact=art,
                chosen=picked,
                options=tuple(every) if len(every) > 1 else (),
            )
        )
    return out


def merge_view(
    artifact: int,
    url: str,
    pull_state: str,
    title: str,
    base: str,
    entries: Sequence[Entry],
    recipe: tuple[str, str, Sequence[str]] | None,
    working: bool,
    now: float,
    names: Mapping[str, str],
    repository: str,
    card: int,
) -> MergeView | None:
    """What the Director may merge on the pull request `url` (deposit `artifact`, which GitHub says `pull_state`, `title`, `base`), from the journal's lines `merge` (card 471): None when its artifact type cites no
    `recipe` (`id`, `label`, command), or when GitHub says the pull request is merged or closed, or the journal ends a merge on `merged` (a pull request
    does not reopen, whatever a cache says); a merge under way is still shown, `running`. `working`: an agent works on the card, which dims it."""
    if not artifact or recipe is None:
        return None
    state = d.merge_state(entries, artifact, now)
    if state == "merged" or (pull_state in ("merged", "closed") and state != "running"):
        return None
    last = next((e for e in reversed(entries) if e.kind == "merge" and e.data.get("artifact") == str(artifact)), None)
    outcome = last.data.get("outcome", "") if last and last.data.get("phase") == "end" else ""
    code = last.data.get("code") if last else None
    number = (pulled(url) or ("", 0))[1]
    return MergeView(
        artifact=artifact, number=number, title=title, base=base, recipe=recipe[0], label=recipe[1],
        command=d.merge_argv(recipe[2], url, number, repository, card), state=state, blocked="WORKING" if working else "",
        by=key(last.actor) if last else "", by_name=shown(last.actor, names) if last else "", at=last.at if last else "",
        code=int(code) if code is not None and code.lstrip("-").isdigit() else None,
        outcome="failed" if outcome == "failed" else "timeout" if outcome == "timeout" else "unmerged" if outcome == "unmerged" else "", tail=last.data.get("tail", "") if last else "",
    )  # fmt: skip


def publish_view(
    artifact: int,
    url: str,
    pull_state: str,
    title: str,
    entries: Sequence[Entry],
    run: Sequence[str],
    prefix: str,
    others: Collection[str],
    named: Callable[[int], int],
    repository: str,
    card: int,
) -> PublishView | None:
    """What the Director may publish of his review on the pull request `url` (deposit `artifact`, which GitHub says `pull_state`, `title`) from the
    journal (card 545): None when no pull request was read or it is no longer open. `run` is the command its type's `publish` recipe cites (empty: `RECIPE`);
    `count` is `d.unpublished`, the rule the verb publishes by, and `lines`, `body` and `at` the last line `publish` that ended `published`."""
    if not artifact or pull_state in ("merged", "closed"):
        return None
    number = (pulled(url) or ("", 0))[1]
    last = next(
        (
            e
            for e in reversed(entries)
            if e.kind == "publish" and e.data.get("artifact") == str(artifact) and e.data.get("outcome") == "published"
        ),
        None,
    )
    return PublishView(
        artifact=artifact, number=number, title=title, command=d.merge_argv(run, url, number, repository, card, "{review}"),
        count=len(d.unpublished(entries, prefix, others, artifact, named)),
        blocked="PUBLISHING" if d.publish_open(entries, artifact) else "" if run else "RECIPE",
        lines=int(last.data.get("lines", "0")) if last else 0, body=int(last.data.get("body", "0")) if last else 0, at=last.at if last else "",
    )  # fmt: skip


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
        pulls=[
            DiffPull(
                artifact=n,
                number=(pulled(url) or ("", 0))[1],
                url=url,
                state=p.state if p else "",
                title=p.title if p else "",
                read=n == w.artifact,
            )
            for n, url, p in w.options
        ],
        chosen=w.chosen,
        artifact=w.artifact,
        stale=not fresh and read.base.remote and w.base_from != "default",
        copied=bool(copied),
        fetched_at=read.fetched_at,
    )
