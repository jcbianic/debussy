"""service: `Cards`, the deep module of the Card brick. Everything else (the ledger, the journal, the sessions a card owns) sits behind
its verbs:

  create(req, caller)           a new card: its title, brief, board and first state; the journal's first line says who created it
  get(key)                      a card, archived or not: its journal, the sessions it owns, and on a board the states it may be
                                moved to
  list(board=, state=, query=, archived=)  the cards not archived (by default), newest first, a page of them and how many match
  set_state(key, to, caller)    the card's state becomes `to` (a word its board admits), and the journal says so; the same word again
                                changes nothing; refused on an archived card
  archive(key, caller, reason)  out of the default lists and off its board, kept with its journal, which says who and why; nothing is
                                stopped, its sessions stay its own
  unarchive(key, caller, reason)  back in the lists and on its board (at its state: a stray if its board no longer declares it), its
                                state free to change again; the journal says who and why
  on_board(board)               a board's cards not archived in its columns, each with the states it may be moved to (and why not)

The core gives a state no meaning (`model`): a card's board does. A card on a board is born in the board's first state and enters
another only when its board admits it (`Boards.admit`: a state it declares, from where the card is); the moves a card is shown
are its board's judgement of each state (`Boards.moves`), the same rule. A card on no board takes any well-formed word. Each write reads what it decides on and writes in ONE transaction (BEGIN IMMEDIATE) under the ledger's lock, shared with the other
bricks wired on the same ledger."""

from __future__ import annotations

from collections.abc import Callable

from debussy.board import Boards, checked_id, checked_state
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
    EntryView,
    NewCard,
    PlacedCard,
)
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import now
from debussy.kernel.errors import invalid, not_found, refused
from debussy.kernel.sqlite import Ledger
from debussy.kernel.text import checked_title
from debussy.session import Sessions


class Cards:
    def __init__(self, ledger: Ledger, sessions: Sessions, boards: Boards, *, clock: Callable[[], str] = now):
        self._store, self._sessions, self._boards, self._clock = CardStore(ledger), sessions, boards, clock
        self._lock = ledger.lock

    # ------------------------------------------------------------------------------------------------------------------ writes

    def create(self, req: NewCard, caller: Caller = DIRECTOR) -> CardView:
        title = checked_title(req.title, required=True)
        board = checked_id(req.board) if req.board.strip() else ""
        state = checked_state(req.state) if req.state.strip() else ""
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
        state = checked_state(to)
        with self._lock, self._store.transaction():
            c = self._need(key)
            if c.archived_at is not None:
                raise refused("ARCHIVED", f"carte {c.id} archivée : son état ne change plus")
            if c.state != state:
                if c.board:
                    self._boards.admit(c.board, c.state, state)
                at = self._clock()
                self._store.set_state(c.id, state, at)
                self._store.write(Entry(c.id, at, caller, "state", state))
            return CardView.of(self._need(key))

    def archive(self, key: str, caller: Caller = DIRECTOR, reason: str = "") -> CardView:
        """Out of the default lists and off its board; the card and its journal are kept, and the journal says who archived it and why.
        Idempotent: the first archiving stays. Nothing is stopped: the sessions it owns stay its own."""
        with self._lock, self._store.transaction():
            c = self._need(key)
            if c.archived_at is None:
                at = self._clock()
                self._store.archive(c.id, at, at)
                self._store.write(Entry(c.id, at, caller, "archived", reason.strip()))
            return CardView.of(self._need(key))

    def unarchive(self, key: str, caller: Caller = DIRECTOR, reason: str = "") -> CardView:
        """Back in the default lists and on its board, at the state it was archived at (a stray if its board no longer declares it), and
        its state may change again; the journal says who brought it back and why. Idempotent: a card not archived is left as it is."""
        with self._lock, self._store.transaction():
            c = self._need(key)
            if c.archived_at is not None:
                at = self._clock()
                self._store.archive(c.id, None, at)
                self._store.write(Entry(c.id, at, caller, "unarchived", reason.strip()))
            return CardView.of(self._need(key))

    # ------------------------------------------------------------------------------------------------------------------- reads

    def get(self, key: str) -> CardDetail:
        with self._lock:
            c = self._need(key)
            return CardDetail(
                card=CardView.of(c),
                journal=[EntryView.of(e) for e in self._store.journal(c.id)],
                sessions=self._sessions.list(owner=f"card:{c.id}", archived=None).sessions,
                moves=self._boards.moves(c.board, c.state) if c.board and c.archived_at is None else [],
            )

    def list(
        self, *, board: str = "", state: str = "", query: str = "", archived: bool | None = False, limit: int = 0, offset: int = 0
    ) -> CardListing:
        """The cards, newest first, narrowed by what is given (`query`: a text searched in the title and the brief; `archived`: by
        default the cards not archived, True the archived ones, None all). A page: `limit` cards (0: all) after `offset` skipped;
        `total` says how many match, whatever the page."""
        if limit < 0 or offset < 0:
            raise invalid("PAGE", f"page invalide : limit et offset comptent des cartes, pas {limit}, {offset}")
        with self._lock:
            found = self._store.listed(board=board, state=state, query=query, archived=archived, limit=limit, offset=offset)
            total = self._store.counted(board=board, state=state, query=query, archived=archived)
            return CardListing(cards=[CardView.of(c) for c in found], total=total)

    def on_board(self, board: str) -> CardsOnBoard:
        """A board's cards not archived (the 500 newest), placed in its columns at their state, each with the states it may be moved to
        and why its board refuses the others (`Boards.moves`, asked once per state); those at a state the board does not declare are
        `strays`. Its board is read from the ledger alone (`Boards.view`): the console polls it."""
        b = self._boards.view(board)  # the ledger's: what the board's page polls reads no file
        with self._lock:
            found = self._store.listed(board=b.id, limit=500)
            total = self._store.counted(board=b.id)
        moves = {s: self._boards.moves(b.id, s) for s in {c.state for c in found}}
        placed = {c.id: PlacedCard(card=CardView.of(c), moves=moves[c.state]) for c in found}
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

    def _need(self, key: str) -> CardEntry:
        c = self._store.card(d.key(key))
        if c is None:
            raise not_found("UNKNOWN", f"pas de carte {key!r}")
        return c
