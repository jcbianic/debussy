"""issue_groups: `BoardIssueGroups`, the groups of issues and of pull requests a board arms its cards from (ADR 0029), what `Boards.issue_groups`
is. A group is a filter on one of the board's repositories, kept by the ledger, this machine's, never by the board's file. The instance's
`[[groups]]`, which range the boards themselves, are another thing: they only give `on_every_board` its order.

    set(key, req, caller)         a new group, or one's label and filters changed; the one a routine arms from is the Director's alone
    remove(key, group, caller)    one removed, the cards armed from it left as they are
    on_every_board()              the issue groups of every board that has some, by its id, in one read: what the plan asks
    source(board, group, kind)    one of them and the repository it reads: what Card reads GitHub by (`card.board.IssueGroups`)

It reads no GitHub: which issues a group finds is Card's to ask."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Any

from debussy.board import definition
from debussy.board import model as d
from debussy.board import reading as rd
from debussy.board.reading import Reading
from debussy.board.records import BoardEntry
from debussy.board.store import BoardStore
from debussy.board.views import GroupIssues, IssueGroups, IssueSource, issue_group_view
from debussy.kernel.caller import DIRECTOR, Caller, is_director
from debussy.kernel.errors import invalid, not_found, refused
from debussy.kernel.instance import Group


class BoardIssueGroups:
    def __init__(self, reading: Reading, lock: Any, store: BoardStore, *, product: str, board_groups: Callable[[], Sequence[Group]]):
        """`product`: the instance's, a board's repository by default; `board_groups`: the instance's `[[groups]]` of boards, read at each ask."""
        self._reading, self._lock, self._store = reading, lock, store
        self._product, self._board_groups = product, board_groups

    def set(self, key: str, req: GroupIssues, caller: Caller = DIRECTOR) -> IssueGroups:
        """One of the board's issue groups set: a new one comes after the others, one set again keeps its place and takes its new label
        and filters. Kept by the ledger, the machine's (ADR 0029). Returns the board's groups."""
        self._keep_label(key, req.id, caller)  # who set it is kept nowhere: the machine's setting, not the instance's history
        g = d.checked_group(
            req.id, req.label, req.state, self._assignee_of(req), req.milestone, req.status, req.repository, req.kind, req.labels
        )
        with self._lock, self._store.transaction():
            b = self._reading.need(key)
            id = rd.without_model(b)
            if any(x.id == g.id and x.kind != g.kind for x in self._store.groups(id)):
                raise invalid("GROUP", f"le groupe {g.id!r} existe, d'un autre genre (issues ou PR) : retirez-le d'abord (`board ungroup`)")
            which, _, _ = self._reading.repository_of(b, g.repository, tolerant=True)  # the default one is kept as '', whatever its id
            self._store.set_group(id, replace(g, repository=which))
            return self._group_views(b)

    def remove(self, key: str, group: str, caller: Caller = DIRECTOR) -> IssueGroups:
        """One of the board's issue groups removed; the cards armed from its issues stay as they are. Returns the board's groups."""
        self._keep_label(key, group, caller)
        with self._lock, self._store.transaction():
            id = rd.without_model(self._reading.need(key))
            if not self._store.drop_group(id, group.strip()):
                raise not_found("GROUP", f"le board {id} n'a pas de groupe d'issues {group!r}")
            return self._group_views(self._reading.need(key))

    def on_every_board(self) -> dict[str, list[str]]:
        """The issue groups of every board that has some, by its id, in the order of `Boards.list`: each group by its id, in the order it was set.
        Every board's in one read of the ledger, for who asks them all (the plan); what a group filters is said by the board (`Boards.get`)."""
        with self._lock:
            kept = self._store.issue_groups()
        return {board: kept[board] for board in sorted(kept, key=rd.order(self._board_groups()))}

    def source(self, board: str, group: str = "", kind: str = "issues") -> IssueSource:
        """One of the board's groups of `kind` (`issues`, or `pulls`; "" the first of that kind) and the repository it reads on GitHub: what a
        card is armed from, which the Card brick reads (ADR 0065, D8). Refused when the board has no such group (a group of the other kind
        is none) or no repository."""
        with self._lock:
            b = self._reading.need(board)
            groups = self._store.groups(b.id)
        x = rd.read(b)
        groups = [y for y in groups if y.kind == kind]
        g = next((y for y in groups if y.id == group.strip() or not group.strip()), None)
        if g is None:
            known = ", ".join(y.id for y in groups) or "il n'en a aucun : réglez-les dans sa configuration"
            what = "groupe de PR" if kind == "pulls" else "groupe d'issues"
            raise invalid("GROUP", f"le board « {x.name} » n'a pas de {what} {group!r} : {known}")
        found_in = definition.repositories_of(x, self._product)
        if g.repository and not any(r.id == g.repository for r in found_in):
            raise refused(
                "REPOSITORY", f"le dépôt {g.repository} n'est plus dans le board « {x.name} » : refaites ou retirez son groupe {g.id!r}"
            )
        repository = next((r.repository for r in found_in if (r.id == g.repository if g.repository else r.default)), "")
        if not repository:
            raise not_found(
                "NO_REPOSITORY", f"le board {b.id} n'a pas de dépôt : son fichier n'en nomme pas, et l'instance n'a pas de Product"
            )
        return IssueSource(board=b.id, group=issue_group_view(g, found_in), repository=repository)

    def _keep_label(self, key: str, group: str, caller: Caller) -> None:
        """An issue group a routine arms from is the Director's to change or remove (REFUSED `DIRECTOR` to anyone else): its label is
        the Director's go for the issues that carry it."""
        if is_director(caller):
            return
        group = group.strip()
        arming = next((r for r in self._reading.rules(self._reading.need_read(key).id).routines if r.arms and r.arms.group == group), None)
        if arming:
            raise refused(
                "DIRECTOR", f"la routine « {arming.id} » arme les issues du groupe « {group} » : son filtre est au Directeur seul"
            )

    @staticmethod
    def _assignee_of(req: GroupIssues) -> str:
        """Whom a group is assigned to: what the caller said, else `@me` for an issue group and anyone for a pull request group."""
        return req.assignee if req.assignee is not None else "" if req.kind == "pulls" else "@me"

    def _group_views(self, b: BoardEntry) -> IssueGroups:
        """The board's issue groups, each on the id of the repository it reads (those of the file's, none when it no longer reads)."""
        found = () if rd.problem(b.definition) else definition.repositories_of(rd.parsed(b.definition), self._product)
        return IssueGroups(board=b.id, groups=[issue_group_view(x, found) for x in self._store.groups(b.id)])
