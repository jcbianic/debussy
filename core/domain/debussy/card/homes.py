"""homes: `Homes`, which card a session belongs to, and so what it may write (ADR 0047), private to the brick (neither exported nor pinned). A
verb that writes on a card asks `own` first, before the ledger's lock is taken. It climbs for one session at a time: `Clones._tied` and
`Activity._jobs` climb for many in one read, by `chains.roots` too.

    of(session)               the card or the board a session belongs to, whether it is a conversation, and the thread it was born with
    own(key, caller)          a session refused the card of another (READ_ONLY, NOT_YOURS), but what `told`, `own` and `aimed` let through
    card(caller), director(caller)   the card the caller's session works for, and its Director
    kin(c, sessions)          those of these sessions whose card is linked to `c`, a parent card or a sub-card of it included"""

from __future__ import annotations

import builtins
from collections.abc import Callable, Iterable
from typing import Any

from debussy.agent import Assignments
from debussy.card import model as d
from debussy.card.board import Board as Boards
from debussy.card.model import CardEntry
from debussy.card.store import CardStore
from debussy.card.views import SessionHome
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind, not_found, refused
from debussy.session import Sessions


class Homes:
    def __init__(
        self,
        store: CardStore,
        lock: Any,
        sessions: Sessions,
        agents: Assignments,
        boards: Boards,
        *,
        confined: Callable[[str], bool],
    ):
        """The objects `Cards` holds; `confined`: whether a thread is one whose conversation writes a card's lot and message alone, Board's
        rule, which `Cards` is given (card 598)."""
        self._store, self._lock, self._sessions, self._agents, self._boards = store, lock, sessions, agents, boards
        self._confined = confined

    def of(self, session: str, named: bool = True) -> tuple[SessionHome, bool, str]:
        """`Cards.home`'s answer, whether the session is a conversation of a board's, and the thread it was born with (`_root`); `named` False: the board's name is not read (and a
        board that is not registered is not told), for a caller that wants the card alone."""
        owner, talk, thread = self._root(session)
        kind, _, ref = owner.partition(":")
        with self._lock:
            c = self._store.card(int(ref)) if kind == "card" and ref.isdigit() else None
        board, name = c.board if c else ref if kind == "board" else "", ""
        if board and named:
            try:
                name = self._boards.rules(board).name
            except DomainError:
                board = ""
        return SessionHome(card=c.id if c else 0, card_title=c.title if c else "", board=board, board_name=name), talk, thread

    def _root(self, session: str) -> tuple[str, bool, str]:
        """The owner a session belongs to, climbing up through its owners (sub-sessions to the root, then the agent that played it and the
        agents that delegated to it), whether the climb went through a read-only conversation (`AssignmentView.read_only`: a board's talk with a recruit, ADR 0079), and the thread of the last assignment on it."""
        root = self._agents.chains.roots([session]).get(session)
        if root is None:
            id = self._sessions.get(session).session.id
            root = self._agents.chains.roots([id]).get(id)
        if root is None:
            raise not_found("NOT_FOUND", f"la session {session!r} n'appartient à rien : un de ses propriétaires n'existe plus")
        return root

    def own(self, key: str, caller: Caller, told: bool = False, *, own: bool = False, aimed: str | None = None) -> None:
        """A session whose home is a card writes on that card alone (`model.own_card`): read before the lock, the home reads the sessions.
        A conversation of a confined thread (`_confined`) writes a card's lot (`own`) or a message (`told`) and nothing else. The link to a parent card (`aimed`: the card aimed at, empty to
        detach) is also posed by the handler of the parent card it has and of the one aimed at (card 642). A message (`told`) also passes between a parent card and its sub-cards, or two linked cards, read for it."""
        if caller.kind != "session":
            return
        try:
            self._sessions.get(caller.ref)
        except DomainError as e:
            if e.kind != Kind.NOT_FOUND:
                raise
            return  # the caller's own session is unknown to the ledger: it belongs to no card, so it is held to none
        home, talk, thread = self.of(caller.ref)  # a chain broken above it fails (not found), never opens the guard
        if talk:
            raise refused(
                "READ_ONLY", "cette session est une conversation du board avec le Directeur : elle lit les cartes, n'en écrit aucune"
            )
        if self._confined(thread) and not (own or told):
            raise refused("NOT_YOURS", "cette session est une conversation du board : elle n'écrit sur une carte que son lot et un message")
        card = d.key(key)
        if aimed is not None and home.card and home.card != card:
            with self._lock:
                c = self._store.card(card)
            if aimed.strip() == str(home.card) or (c and c.parent == home.card):
                return
        kin, linked = None, False
        if told and home.card and home.card != card:
            with self._lock:
                a, b = self._store.card(home.card), self._store.card(card)
                linked = card in self._linked(home.card)
            kin = (a.parent if a else 0, b.parent if b else 0)
        d.own_card(home.card, card, kin, linked)

    def director(self, caller: Caller) -> str:
        """The Director of the card a session works for (empty: a shared card, a caller that is no session, or a session of no card)."""
        c = self.card(caller)
        return c.director if c else ""

    def card(self, caller: Caller) -> CardEntry | None:
        """The card a session works for; None: a caller that is no session, or a session of no card, as a steward's or a
        conversation. Read before the lock, the home reads the sessions."""
        if caller.kind != "session":
            return None
        try:
            home, _, _ = self.of(caller.ref, named=False)
        except DomainError as e:
            if e.kind != Kind.NOT_FOUND:
                raise
            return None
        with self._lock:
            return self._store.card(home.card) if home.card else None

    def kin(self, c: CardEntry, sessions: Iterable[str]) -> builtins.set[str]:
        """Those of `sessions` that belong to the parent card of `c`, one of its sub-cards or a card linked to it: what a message to them is no
        signal of (ADR 0109, card 641)."""
        kin = set()
        with self._lock:
            linked = self._linked(c.id)
        for s in sessions:
            try:
                other, _, _ = self.of(s, named=False)
            except DomainError:
                continue
            with self._lock:
                o = self._store.card(other.card) if other.card else None
            if o and other.card != c.id and (o.id == c.parent or o.parent == c.id or o.id in linked):
                kin.add(s)
        return kin

    def _linked(self, card: int) -> builtins.set[int]:
        """The cards that block `card` and those it blocks, not their own links."""
        return {o.id for end in self._store.links(card) for o, _ in end}
