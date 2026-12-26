"""diffs: `Diffs`, what a card's branch and its pull requests hold, read in git and on GitHub, what `Cards.diffs` is. What is read, repository by
repository, is the pure `branches.py`'s to say; here it is asked of the card's worksite and of GitHub, with the ledger's lock released, and the
comments of the journal are put back on it. The other modules of the brick read a card's branch here alone: a walkthrough held against it
(`_changes`), a review and a decision that carries one (`_seen`), a branch declared (`_branch`), a publication (`_review_read`, `_named`).

    diff(key, pull=0)          the files the card's branch changed, each with its rows and the comments made on them, and where they were read
    links(key, fresh=False)    the links deposited on the card, each with its source and, for a pull request, what GitHub says of it now"""

from __future__ import annotations

import builtins
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from debussy.artifact import FORMS, Artifact, link_kind
from debussy.card import branches as bs
from debussy.card import journal as j
from debussy.card import lines as ln
from debussy.card import measure as ms
from debussy.card import model as d
from debussy.card.board import Board as Boards
from debussy.card.model import CardEntry
from debussy.card.pass_ import Pass
from debussy.card.reading import Reading
from debussy.card.views import CardChange, CardDiff, CardLinks, LinkState, Review
from debussy.card.workplace import Workplace
from debussy.cycle import Cycles, Facts
from debussy.git import FilePatch, Pull, is_pull, pulled
from debussy.journal import Entry, Journal
from debussy.kernel.clock import instant
from debussy.kernel.errors import not_found
from debussy.worksite import Changes, Worksites


@dataclass(frozen=True)
class _Seen:
    """What a review read on one pull request (card 319): the branch and commit of the diff, its comments each at its place, and the
    artifact of the pull request each file was read on (`on`)."""

    branch: str
    commit: str
    found: Sequence[ln.Spotted]
    on: Mapping[str, int]


class Diffs:
    def __init__(
        self,
        lock: Any,
        journals: Journal,
        reading: Reading,
        boards: Boards,
        worksite: Worksites,
        workplace: Workplace,
        pass_: Pass,
        *,
        cycle_for: Callable[[str], Cycles],
        clock: Callable[[], str],
    ):
        """The objects `Cards` holds: `worksite`, asked git and GitHub, `pass_`, whether an agent works on the card, and `workplace`, the name of the
        runner it works at, each with the lock released; `reading` and `journals`, under it."""
        self._lock, self._journals, self._reading, self._boards = lock, journals, reading, boards
        self._worksite, self._workplace, self._pass, self._cycle_for, self._clock = worksite, workplace, pass_, cycle_for, clock

    def diff(self, key: str, pull: int = 0) -> CardDiff:
        """What the card's branch changed, and nothing else: no branch, no diff. Read apart from `get`: it asks `git`, with the lock released.
        `pull` is the artifact of the pull request the Director chose for its repository (card 319; 0: the default read, the last pull request deposited
        unless the card declares); one the card did not deposit is refused, `PULL`, before git or GitHub is asked."""
        with self._lock:
            c = self._reading.need(key)
            journal, held = self._reading.journal(c.id)
        wants, changes = self._branch(c, journal, held, pull=pull)
        at = self._workplace.named(str(c.id))
        branch, files = changes.branch, changes.files
        where = {
            self._path(w, f.path): (w.repository, w.artifact if w.chosen else 0)
            for w, r in zip(wants, changes.reads, strict=True)
            for f in r.files
        }
        at_work = self._pass.at_work(c)
        with self._lock:
            names = self._reading.names(e.actor for e in journal)
            reviewed = j.reviews(journal, files, names, self._read_on(wants, changes), self._named(c, held))
            outdated = j.outdated_anchors(held, files)
        now = instant(self._clock()).timestamp()
        recipes = {w.artifact: self._recipe(c, held[w.artifact].deposit.type) for w in wants if w.artifact in held}
        publishers = {w.artifact: self._publisher(c, held[w.artifact].deposit.type) for w in wants if w.artifact in held}
        named = self._named(c, held)
        repositories = self._boards.repositories(c.board) if c.board else []
        return CardDiff(
            card=c.id,
            branch=branch,
            files=[
                CardChange.model_validate(
                    {
                        **vars(f),
                        "comments": reviewed[f.path],
                        "repository": where[f.path][0],
                        "pull": where[f.path][1],
                        "nature": ms.nature_of(f.path),
                    }
                )
                for f in files
            ],
            sources=[
                bs.said(w, read, copied, fresh).model_copy(
                    update={
                        "runner_name": at if copied else "",
                        "merge": bs.merge_view(
                            w.artifact,
                            w.pull,
                            w.pull_state,
                            w.pull_title,
                            w.pull_base,
                            journal,
                            recipes.get(w.artifact),
                            at_work,
                            now,
                            names,
                            w.name,
                            c.id,
                        ),
                        "publish": bs.publish_view(
                            w.artifact,
                            w.pull,
                            w.pull_state,
                            w.pull_title,
                            journal,
                            publishers.get(w.artifact, []),
                            w.prefix,
                            [r.id for r in repositories if not r.default and r.id != w.repository],
                            named,
                            w.name,
                            c.id,
                        ),
                    }
                )
                for w, read, copied, fresh in zip(wants, changes.reads, changes.copied, changes.fresh, strict=True)
            ],
            outdated=outdated,
        )

    def links(self, key: str, fresh: bool = False) -> CardLinks:
        """Every link deposited on the card, with its source read from its address (a pull request by the module Git's rule, the
        others by the module Artefact's) and, for each pull request's address, what GitHub says of it, read on demand with the
        lock released (`pull`): no other address leaves Debussy, and a pull request GitHub cannot say (no `gh`) comes with no state.
        Neither is kept in the ledger: the source is read from its address at each look; what GitHub says is the module Git's, kept a minute in memory and read anew when the Director asks (`fresh`)."""
        with self._lock:
            c = self._reading.need(key)
            held = self._reading.held(c.id)
            journal = self._journals.of(d.owner(c.id))
            repositories = {r.repository.casefold(): r.repository for r in self._boards.repositories(c.board)} if c.board else {}
        deposits = [(n, a.deposit) for n, a in held.items() if a.deposit.url]
        pulls = [(n, x.url) for n, x in sorted(deposits) if is_pull(x.url)]
        names = {r.id: r.repository for r in self._boards.repositories(c.board)} if c.board else {}
        read: dict[str, Pull | None] = {}
        at_work, now = self._pass.at_work(c), instant(self._clock()).timestamp()
        links = []
        for n, x in deposits:
            kind = "pull" if is_pull(x.url) else link_kind(x.url)
            p = None
            if kind == "pull":
                if x.url not in read:
                    read[x.url] = self._worksite.pull(x.url, fresh)
                p = read[x.url]
            repository = repositories.get((pulled(x.url) or ("",))[0], "") if kind == "pull" else ""
            # the act writes under the last deposit of the address: an older line of it tells the same state
            merge = (
                bs.merge_view(
                    bs.pull_named(pulls, names, n),
                    x.url,
                    p.state if p else "",
                    p.title if p else "",
                    p.base if p else "",
                    journal,
                    self._recipe(c, x.type),
                    at_work,
                    now,
                    {},
                    repository,
                    c.id,
                )
                if repository
                else None
            )
            links.append(LinkState(id=n, kind=kind, state=p.state if p else "", title=p.title if p else "", merge=merge))
        return CardLinks(links=links)

    def _branch(
        self,
        c: CardEntry,
        journal: Sequence[Entry],
        held: Mapping[int, Artifact],
        only: str | None = None,
        pull: int = 0,
        alone: bool = False,
    ) -> tuple[list[bs.Want], Changes]:
        """What the card's diff is read on and what it read, now, in its worksite: for the board's clones, the default repository's, where
        its cards work (the instance's repository while it has no clone), then each connected repository's that is cloned (`only`: just that one), the `Want` of
        each (`branches.wanted`, from what the card declared in `journal`) and what was read there. `pull` is the artifact of the pull request the
        Director chose (0: none): one that is no pull request of a repository read here is refused, `PULL`, before git or GitHub is asked; `alone`
        reads only the repository of that pull request (a review's comments are checked against it alone), and is refused, `PULL`, when that pull request is not the one read. Its files are named by the repository's id (`api/src/x.py`)."""
        if not c.board:
            if pull:
                raise not_found("PULL", f"carte {c.id} : cette PR n'est pas l'une de celles que la carte a déposées dans un dépôt lu")
            return [], Changes()
        repositories = self._boards.repositories(c.board)
        default = next((r for r in repositories if r.default), None)
        default_id = default.id if default else ""
        clones = [
            (default_id, True, self._boards.workdir(c.board), default.repository if default else ""),
            *((r.id, False, r.path, r.repository) for r in repositories if not r.default and r.present),
        ]
        declared = j.declared(journal)
        deposits = [(n, a.deposit.url) for n, a in sorted(held.items()) if is_pull(a.deposit.url)]
        names = {r.id: r.repository for r in repositories}
        tied = bs.pulls_of(deposits, names)
        if pull:
            pull = bs.pull_named(deposits, names, pull)
            where = {repo for repo, *_ in clones for n, _ in tied.get(repo, ()) if n == pull}
            if not pull or not where:
                raise not_found("PULL", f"carte {c.id} : cette PR n'est pas l'une de celles que la carte a déposées dans un dépôt lu")
            if alone:
                only = next(iter(where))
        clones = [x for x in clones if only is None or x[0] == only]
        pulls = {
            repo: [
                (n, url, self._worksite.pull(url) if len(tied[repo]) > 1 or not all(declared.get(repo, ("", ""))) else None)
                for n, url in tied[repo]
            ]
            for repo, *_ in clones
            if repo in tied
        }
        lent: dict[str, tuple[str, str]] = {}  # what the parent card declared, read in her journal: GitHub is not asked (ADR 0109)
        if c.parent:
            with self._lock:
                lent = j.declared(self._journals.of(d.owner(c.parent)))
        wants = bs.wanted(c.id, clones, declared, pulls, lent, pull)
        if alone and not any(
            w.artifact == pull for w in wants
        ):  # a pull GitHub cannot read is read as the default: a review is refused, not moved there
            raise not_found("PULL", f"carte {c.id} : cette PR n'a pas pu être lue, les commentaires ne sont pas posés sur une autre")
        found = self._worksite.changes(str(c.id), [(w.prefix, w.name, Path(w.clone), w.head, w.base) for w in wants])
        return wants, found

    def _changes(self, c: CardEntry, journal: Sequence[Entry], held: Mapping[int, Artifact]) -> tuple[Changes, str]:
        """The diff of the card's branch as git says it now, and what stops it (`_nothing`; empty: nothing). Called with the lock released."""
        wants, changes = self._branch(c, journal, held)
        return changes, self._nothing(wants, changes)

    def _review_read(self, c: CardEntry, artifact: int) -> tuple[tuple[FilePatch, ...], str, str, tuple[str, ...]]:
        """What a review is published against (card 545): the diff of the repository of the pull request `artifact`, as the worksite reads it
        now with the lock released, its head's commit, the prefix its files take and the prefixes of the board's other repositories."""
        with self._lock:
            journal, held = self._reading.journal(c.id)
        wants, changes = self._branch(c, journal, held, pull=artifact, alone=True)
        i = next(i for i, w in enumerate(wants) if w.artifact == artifact)
        others = tuple(r.id for r in self._boards.repositories(c.board) if not r.default and r.id != wants[i].repository)
        return tuple(changes.reads[i].files), changes.reads[i].commit, wants[i].prefix, others

    def _seen(self, key: str, line: Review) -> builtins.list[_Seen]:
        """What a review reads first, the lock released: for each pull request its comments were written on (card 319; 0: the default read),
        in the order of the send, the diff of the card's branch as git says it now (its branch, its last commit; a chosen pull request reads
        its own repository alone), and each of those comments at its place in it (`lines.spotted`), or refused: a refusal names a comment
        by its rank in the send. Which pull request each file was read on is kept to write beside its comment."""
        with self._lock:
            c = self._reading.live(key)
            journal, held = self._reading.journal(c.id)
        groups: dict[int, builtins.list[int]] = {}
        for rank, x in enumerate(line.comments):
            groups.setdefault(x.pull, []).append(rank)
        seen = []
        for pull, ranks in groups.items():
            wants, changes = self._branch(c, journal, held, pull=pull, alone=pull != 0)
            gap = self._nothing(wants, changes)
            found = ln.spotted(
                c.id, [line.comments[r] for r in ranks], changes.branch, changes.files, changes.commit, gap, [r + 1 for r in ranks]
            )
            seen.append(_Seen(changes.branch, changes.commit, found, self._read_on(wants, changes)))
        return seen

    def _named(self, c: CardEntry, held: Mapping[int, Artifact]) -> Callable[[int], int]:
        """The artifact that names the pull request an artifact deposited holds (`branches.pull_named`: the last deposit of its address); 0 for none."""
        deposits = [(n, a.deposit.url) for n, a in sorted(held.items()) if is_pull(a.deposit.url)]
        names = {r.id: r.repository for r in self._boards.repositories(c.board)} if c.board else {}
        return lambda n: bs.pull_named(deposits, names, n)

    @staticmethod
    def _nothing(wants: list[bs.Want], changes: Changes) -> str:
        """What stops a diff, as a refusal says it: the first thing missing in the clones read, and where it was looked for; empty when nothing is."""
        for w, read, copied, fresh in zip(wants, changes.reads, changes.copied, changes.fresh, strict=True):
            if (s := bs.said(w, read, copied, fresh)).missing:
                at = f"clone {s.clone}" if s.missing == "clone" else f"{', '.join(s.looked)} dans {s.clone} ({s.missing_from})"
                return {"clone": f"clone illisible : {s.clone}", "base": f"base introuvable : {at}", "head": f"tête introuvable : {at}"}[
                    s.missing
                ]
        return ""

    @staticmethod
    def _read_on(wants: builtins.list[bs.Want], changes: Changes) -> dict[str, int]:
        """The artifact of the pull request each file of a read was read on (0: none was), by the file's path as the diff names it."""
        return {Diffs._path(w, f.path): w.artifact for w, r in zip(wants, changes.reads, strict=True) for f in r.files}

    @staticmethod
    def _path(w: bs.Want, path: str) -> str:
        """The path of a file of a read as the diff names it: by the repository's id when it is not the default one."""
        return f"{w.prefix}/{path}" if w.prefix else path

    def _recipe(self, c: CardEntry, type: str) -> tuple[str, str, builtins.list[str]] | None:
        """The recipe the link type `type` cites, `(id, label, command)`; None when it is no link or cites none (card 471)."""
        a = self._cycle_for(c.board).cards.artifact(Facts(type=c.type), type) if c.board else None
        return (a.recipe, a.label, a.run) if a and FORMS[a.form].recipe == "merges" and a.run else None

    def _publisher(self, c: CardEntry, type: str) -> builtins.list[str]:
        """The command of the recipe the link type `type` cites under `publish` (card 545); empty when it is no link or cites none."""
        a = self._cycle_for(c.board).cards.artifact(Facts(type=c.type), type) if c.board else None
        return builtins.list(a.publish_run) if a and FORMS[a.form].recipe == "merges" else []
