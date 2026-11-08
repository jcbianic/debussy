"""service: `Cards`, the deep module of the Card brick. Everything else (the ledger, the journal, the sessions a card owns) sits behind
its verbs:

  create(req, caller)           a new card: its title, brief, board and first state; the journal's first line says who created it
  get(key)                      a card: its journal, the sessions it owns
  list(board=, state=, query=)  the cards, newest first, a page of them and how many match
  set_state(key, to, caller)    the card's state becomes `to` (a word), and the journal says so; the same word again changes nothing
  delete(key, caller)           the card and its journal are gone; refused while a session is owned by it

The core gives a state no meaning (`model`): until the Board brick says which states a board has, any well-formed word is accepted.
Each write reads what it decides on and writes in ONE transaction (BEGIN IMMEDIATE) under the ledger's lock, shared with the other
bricks wired on the same ledger."""

from __future__ import annotations

from collections.abc import Callable

from debussy.card import model as d
from debussy.card.model import CardEntry, Entry
from debussy.card.store import CardStore
from debussy.card.views import CardDetail, CardListing, CardView, Deleted, EntryView, NewCard
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import now
from debussy.kernel.errors import invalid, not_found
from debussy.kernel.sqlite import Ledger
from debussy.session import Sessions


class Cards:
    def __init__(self, ledger: Ledger, sessions: Sessions, *, clock: Callable[[], str] = now):
        self._store, self._sessions, self._clock = CardStore(ledger), sessions, clock
        self._lock = ledger.lock

    # ------------------------------------------------------------------------------------------------------------------ writes

    def create(self, req: NewCard, caller: Caller = DIRECTOR) -> CardView:
        title, board, state = d.checked(req.title, req.board, req.state)
        with self._lock, self._store.transaction():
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

    def _need(self, key: str) -> CardEntry:
        c = self._store.card(d.key(key))
        if c is None:
            raise not_found("UNKNOWN", f"pas de carte {key!r}")
        return c
