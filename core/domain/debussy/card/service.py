"""service: `Cards`, the deep module of the Card brick. Everything else (the ledger, the journal, the sessions a card owns) sits behind
its verbs:

  create(req, caller)           a new card: its title, brief, board and first state; the journal's first line says who created it
  get(key)                      a card: its journal, the sessions it owns
  list(board=, state=, query=)  the cards, newest first, a page of them and how many match
  set_state(key, to, caller)    the card's state becomes `to` (a word its board admits), and the journal says so; the same word again
                                changes nothing
  delete(key, caller)           the card and its journal are gone; refused while a session is owned by it
  on_board(board)               a board's cards in its columns, each with the states it may be moved to

The core gives a state no meaning (`model`): a card's board does. A card on a board is born in the board's first state and enters
another only when its board admits it (`Boards.admit`: a state it declares, from where the card is, its conditions holding on the card's
facts); a card on no board takes any well-formed word. Each write reads what it decides on and writes in ONE transaction (BEGIN IMMEDIATE) under the ledger's lock, shared with the other
bricks wired on the same ledger."""

from __future__ import annotations

from collections.abc import Callable

from debussy.board import Boards, Facts
from debussy.card import model as d
from debussy.card.model import CardEntry, Entry
from debussy.card.store import CardStore
from debussy.card.views import (
    CardColumn,
    CardDetail,
    CardLane,
    CardListing,
    CardsOnBoard,
    CardView,
    Deleted,
    EntryView,
    NewCard,
    PlacedCard,
)
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import now
from debussy.kernel.errors import invalid, not_found
from debussy.kernel.sqlite import Ledger
from debussy.session import Sessions


class Cards:
    def __init__(self, ledger: Ledger, sessions: Sessions, boards: Boards, *, clock: Callable[[], str] = now):
        self._store, self._sessions, self._boards, self._clock = CardStore(ledger), sessions, boards, clock
        self._lock = ledger.lock

    # ------------------------------------------------------------------------------------------------------------------ writes

    def create(self, req: NewCard, caller: Caller = DIRECTOR) -> CardView:
        title, board, state = d.checked(req.title, req.board, req.state)
        with self._lock, self._store.transaction():
            if board:
                first = self._boards.first(board)
                if state and state != first:
                    raise invalid("STATE", f"une carte du board {board} naît à {first}, pas à {state}")
                state = first
            at = self._clock()
            c = self._store.add_card(
                CardEntry(title, at, brief=req.brief.strip(), board=board, state=state, updated_at=at, requester=caller)
            )
            self._store.write(Entry(c.id, at, caller, "created", title))
            if state:
                self._store.write(Entry(c.id, at, caller, "state", state))
            return CardView.of(c)

    def set_state(self, key: str, to: str, caller: Caller = DIRECTOR) -> CardView:
        state = d.word(to)
        with self._lock, self._store.transaction():
            c = self._need(key)
            if c.state != state:
                if c.board:
                    self._boards.admit(c.board, self._facts(c), state)
                at = self._clock()
                self._store.set_state(c.id, state, at)
                self._store.write(Entry(c.id, at, caller, "state", state))
            return CardView.of(self._need(key))

    def delete(self, key: str, caller: Caller = DIRECTOR) -> Deleted:
        with self._lock, self._store.transaction():
            c = self._need(key)
            owned = self._sessions.list(owner=f"card:{c.id}", archived=None, limit=1).total
            if owned:
                raise invalid("HAS_SESSIONS", f"carte {c.id} : {owned} session(s) lui appartiennent, elle ne peut pas être supprimée")
            self._store.delete(c.id)
            return Deleted(id=c.id, title=c.title)

    # ------------------------------------------------------------------------------------------------------------------- reads

    def get(self, key: str) -> CardDetail:
        with self._lock:
            c = self._need(key)
            return CardDetail(
                card=CardView.of(c),
                journal=[EntryView.of(e) for e in self._store.journal(c.id)],
                sessions=self._sessions.list(owner=f"card:{c.id}", archived=None).sessions,
            )

    def list(self, *, board: str = "", state: str = "", query: str = "", limit: int = 0, offset: int = 0) -> CardListing:
        """The cards, newest first, narrowed by what is given (`query`: a text searched in the title and the brief). A page: `limit`
        cards (0: all) after `offset` skipped; `total` says how many match, whatever the page."""
        if limit < 0 or offset < 0:
            raise invalid("PAGE", f"limit and offset are counts of cards: {limit}, {offset}")
        with self._lock:
            found = self._store.listed(board=board, state=state, query=query, limit=limit, offset=offset)
            return CardListing(cards=[CardView.of(c) for c in found], total=self._store.counted(board=board, state=state, query=query))

    def on_board(self, board: str) -> CardsOnBoard:
        """A board's cards (the 500 newest), placed in its columns at their state, each with the states its board lets it be moved to by
        `from`; those at a state the board does not declare are `strays`."""
        b = self._boards.get(board).board
        with self._lock:
            found = self._store.listed(board=b.id, limit=500)
            total = self._store.counted(board=b.id)
        placed = {c.id: PlacedCard(card=CardView.of(c), targets=self._boards.targets(b.id, c.state)) for c in found}
        at: dict[str, list[PlacedCard]] = {}
        for c in found:
            at.setdefault(c.state, []).append(placed[c.id])
        states = {s.id: s for s in b.states}
        columns = [
            CardColumn(
                id=col.id,
                label=col.label,
                lanes=[CardLane(state=s, label=states[s].label, start=states[s].start, cards=at.get(s, [])) for s in col.states],
                count=sum(len(at.get(s, [])) for s in col.states),
            )
            for col in b.columns
        ]
        strays = [placed[c.id] for c in found if c.state not in states]
        return CardsOnBoard(board=b.id, columns=columns, strays=strays, total=total)

    def _facts(self, c: CardEntry) -> Facts:
        """What the card's board reads to admit a state: where the card is and the kinds of its journal's lines. Its artifacts, the
        verdicts given on it and its children come with their bricks' tickets: until then, none."""
        return Facts(state=c.state, events=frozenset(e.kind for e in self._store.journal(c.id)))

    def _need(self, key: str) -> CardEntry:
        c = self._store.card(d.key(key))
        if c is None:
            raise not_found("UNKNOWN", f"pas de carte {key!r}")
        return c
