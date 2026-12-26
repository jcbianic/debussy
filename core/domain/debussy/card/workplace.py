"""workplace: `Workplace`, at which runner and in which folder a card works, private to the brick (neither exported nor pinned). Card reads the
register of the runners here alone, whoever asks: the worksites, the servers, the deposits, the diff, the clone's tree.

    at(key)            the runner a card's key works at, empty for the Hub: what the worksites are given as their `where`
    named(key)         the name of that runner, as a person reads it
    runners(cards)     the runner of each of these cards, in one read of the handlers
    folder(worksite, boards, c, a)   the home of a card's worksite and, in it, the work folder of the repository of an artifact type"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from debussy.agent import Assignments
from debussy.card import model as d
from debussy.card.board import Board as Boards
from debussy.card.model import CardEntry
from debussy.card.store import CardStore
from debussy.cycle import ArtifactTypeView
from debussy.runners import Runners
from debussy.worksite import Worksites


class Workplace:
    def __init__(self, store: CardStore, lock: Any, agents: Assignments, runners: Runners | None, where: Callable[[str], str]):
        """`runners`: the register (None: every card works at the Hub); `where`: the runner a card's key is said to work at whatever the
        register says, empty when nothing is said (a test's: `Cards` is given it)."""
        self._store, self._lock, self._agents = store, lock, agents
        self._runners, self._said_where = runners, where

    def at(self, key: str) -> str:
        """The runner a card's key works at, said once for the worksite and the diff: the one `where` says, else `_runner_of`'s."""
        return self._said_where(key) or self._runner_of(key)

    def named(self, key: str) -> str:
        """The name of the runner a card's key works at, as a person reads it (its id when the register does not know it); empty for the Hub's."""
        runner = self.at(key)
        if not runner or self._runners is None:
            return runner
        return next((r.name for r in self._runners.list() if r.id == runner), runner)

    def runners(self, cards: Sequence[CardEntry]) -> dict[int, str]:
        """The runner each of these cards works at, in one read (`_runners_of`); one the `where` hook places is left out."""
        directors = {c.id: c.director for c in cards}
        return self._runners_of([c.id for c in cards if not self._said_where(str(c.id))], directors.__getitem__)

    def _runner_of(self, key: str) -> str:
        """The runner a card's key works at (`_runners_of`, for one card)."""
        if not key.isdigit():
            return ""

        def director(id: int) -> str:
            with self._lock:
                c = self._store.card(id)
            return c.director if c is not None else ""

        return self._runners_of([int(key)], director)[int(key)]

    def _runners_of(self, ids: Sequence[int], director: Callable[[int], str]) -> dict[int, str]:
        """The runner each card of `ids` works at (empty: the Hub): the one its handler's session works at, else its Director's live one
        (`Runners.of`; a shared card has none), `director` asked only for a card whose handler says none. One read of the handlers for all,
        one of the register per Director; none of either while the register, which forgets no runner, has the Hub's alone. The only thing
        Card reads of the register (ADR 0106, D8)."""
        if self._runners is None or not any(r.id for r in self._runners.list()):
            return dict.fromkeys(ids, "")
        owned = self._agents.owned_by([d.owner(i) for i in ids])
        of_director: dict[str, str] = {}
        at = {}
        for i in ids:
            handler = owned[d.owner(i)].assignment()
            if handler is not None and handler.current is not None:
                at[i] = str(handler.current.runner)
                continue
            name = director(i)
            if name not in of_director:
                of_director[name] = self._runners.of(name)
            at[i] = of_director[name]
        return at


def folder(worksite: Worksites, boards: Boards, c: CardEntry, a: ArtifactTypeView) -> tuple[str, Path | None]:
    """The home of card `c`'s worksite (empty: it has none) and, in it, the work folder of the repository of artifact type `a`, the
    tree's root (None: no worksite, or a repository the board declares no more). The one place a type's work folder is looked up.
    Called with the lock released."""
    ids = [r.id for r in boards.repositories(c.board)]
    place = worksite.open(str(c.id), ids)
    if place is None:
        return "", None
    if a.repository and a.repository not in ids:
        return place.home, None
    return place.home, Path(place.works[ids.index(a.repository) if a.repository else 0])
