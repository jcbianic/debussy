"""arming: `Arming`, what GitHub offers a board to arm a card from, and which card already holds it (ADR 0029, card 442), what `Cards.arming` is.
A birth that arms (`Arm`, `Pulled`) reads a group's issues (`_issues`) and the card that holds a pull request (`_pull_held`) here, but judges in
its transaction, in its own words, that a card arms or holds it already (`Creation._born`); what a pull request itself refuses is one rule for
both (`births.pull_refusal`). The branches of a clone read here what arming their pull requests would meet (`_annotated`).

    issues(board, group, fresh)   the issues of one of the board's groups, read on GitHub now, each with the card armed from it
    pulls(board, group, fresh)    the open pull requests of one of its pull groups (by labels), each with the card that arms or holds it (ARMED,
                                  HELD) or its refusal (FORK…)
    pull(board, pull)             one pull request read by its address: the same row, its refusal said, nothing armed"""

from __future__ import annotations

from typing import Any

from debussy.artifact import Artifacts
from debussy.card import births as bi
from debussy.card import model as d
from debussy.card.board import Board as Boards
from debussy.card.board import Source as IssueSource
from debussy.card.board import checked_id
from debussy.card.model import GitHub
from debussy.card.reading import Reading
from debussy.card.store import CardStore
from debussy.card.views import ArmableIssue, ArmableIssues, ArmablePull, ArmablePulls, IssueView
from debussy.git import Issue, Pull, pulled
from debussy.kernel.errors import not_found


class Arming:
    def __init__(self, store: CardStore, lock: Any, artifacts: Artifacts, boards: Boards, reading: Reading, gh: GitHub):
        """The objects `Cards` holds; `gh`: GitHub, the one adapter of the instance, asked with the lock released."""
        self._store, self._lock, self._artifacts, self._boards = store, lock, artifacts, boards
        self._reading, self._gh = reading, gh

    def issues(self, board: str, group: str = "", fresh: bool = False) -> ArmableIssues:
        """The issues of one of the board's groups ("" its first), read on GitHub now with the lock released (`_issues`: a read
        of its own, never polled), each with the card not archived armed from it, else the archived one, and how many never had one."""
        source, issues = self._issues(board, group, fresh)
        found = [IssueView.of(source.repository, i) for i in issues]
        with self._lock:
            armed = self._store.armed(i.ref for i in found)
            issued = self._store.issued(i.ref for i in found)
        return ArmableIssues(
            board=source.board,
            group=source.group,
            repository=source.repository,
            statuses=d.statuses(issues),
            issues=[ArmableIssue(issue=i, card=armed.get(i.ref), past=None if i.ref in armed else issued.get(i.ref)) for i in found],
            left=sum(i.ref not in issued for i in found),
        )

    def pulls(self, board: str, group: str = "", fresh: bool = False) -> ArmablePulls:
        """The open pull requests of one of the board's pull groups ("" its first), read on GitHub now with the lock released (a read of its
        own, never polled), each with what arming it would meet (`_annotated`); one GitHub says closed or merged anyway is not listed."""
        source = self._boards.issue_groups.source(board, group, "pulls")
        found = [
            p for p in self._gh.pulls(source.repository, tuple(source.group.labels), source.group.assignee, fresh) if p.state == "open"
        ]
        with self._lock:
            pulls = [self._annotated(source.repository, p) for p in found]
            last = self._store.last_pull_type(source.board)
        return ArmablePulls(board=source.board, group=source.group, repository=source.repository, pulls=pulls, last_type=last)

    def pull(self, board: str, pull: str) -> ArmablePull:
        """The pull request a typed address names (as `Pulled.pull` is read), read on GitHub now (`fresh`) with the lock released, with what
        arming it would meet: the refusal is said, not raised, and nothing is armed. NOT_FOUND `PULL` when GitHub does not know it."""
        board = checked_id(board)
        _, repository, number = bi.located(pull, [(r.id, r.repository) for r in self._boards.repositories(board)])
        ref = d.pull_ref(repository, number)
        if (found := self._gh.pull(d.pull_url(ref), True)) is None:
            raise not_found("PULL", f"GitHub ne connaît pas la PR {ref}")
        with self._lock:
            return self._annotated(repository, found, self._store.last_pull_type(board))

    def _issues(self, board: str, group: str, fresh: bool) -> tuple[IssueSource, tuple[Issue, ...]]:
        """One of the board's issue groups and the repository it reads (`Boards.issue_groups.source`), and its issues read on GitHub now through
        the module Git, by the group's filters (`github`), with the lock released: refused when GitHub does not answer."""
        source = self._boards.issue_groups.source(board, group)
        g = source.group
        return source, self._gh.issues(source.repository, g.state, g.assignee, g.milestone, fresh, tuple(g.labels))

    def _annotated(self, repository: str, p: Pull, last_type: str = "") -> ArmablePull:
        """`p` with what arming it would meet: `bi.pull_refusal` first, then the card not archived that arms it (ARMED), then the open card
        that holds it (HELD, `_pull_held`); inside the lock."""
        ref = d.pull_ref(repository, p.number)
        refusal, why = bi.pull_refusal(p, ref) or ("", "")
        card = self._store.armed([ref], by="pull").get(ref)
        if card and not refusal:
            refusal, why = "ARMED", f"la PR {ref} a déjà sa carte : {card}"
        elif not refusal and (card := self._pull_held(ref)):
            refusal, why = "HELD", f"la PR {ref} est tenue par la carte {card}, qui l'a déposée en artefact « pr »"
        return ArmablePull(
            ref=ref, number=p.number, title=p.title, url=p.url, body=p.body, state=p.state, head=p.head, base=p.base, author=p.author,
            draft=p.draft, card=card or None, refusal=refusal, why=why, last_type=last_type,
        )  # fmt: skip

    def _pull_held(self, ref: str) -> int:
        """The number of an open card (see `Reading.is_open`) that holds the pull request `ref` by a deposit of type `pr` whose address is its
        own, 0 when none; inside the caller's transaction."""
        repository, _, number = ref.partition("#")
        for owner, url in self._artifacts.linked("pr", f"/pull/{number}"):
            kind, _, id = owner.partition(":")
            if kind == "card" and pulled(url) == (repository.casefold(), int(number)) and self._open_card(int(id)):
                return int(id)
        return 0

    def _open_card(self, id: int) -> bool:
        c = self._store.card(id)
        return c is not None and self._reading.is_open(c)
