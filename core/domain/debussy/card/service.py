"""service: `Cards`, the deep module of the Card brick. Everything else (the ledger, the journal, the sessions a card owns) sits behind
its verbs:

  create(req, caller)           a new card: its title, brief, board, type and first state; the journal's first lines say who created it,
                                of which type
  get(key)                      a card, archived or not: its journal, the sessions it owns, and on a board where it stands (its outcome),
                                the states it may be moved to and the types it may take
  list(board=, state=, query=, archived=)  the cards not archived (by default), newest first, a page of them and how many match
  set_state(key, to, caller)    the card's state becomes `to` (a word its board admits), and the journal says so; the same word again
                                changes nothing; refused on an archived card
  set_type(key, to, caller)     the card's type becomes `to` (a type its board admits from where the card is), and the journal says so;
                                the same type again changes nothing; refused on an archived card or one with no board
  archive(key, caller, reason)  out of the default lists and off its board, kept with its journal, which says who and why; nothing is
                                stopped, its sessions stay its own
  on_board(board)               a board's cards not archived in its columns, each with the states it may be moved to (and why not)
  types()                       every board's card types, each with its cards not archived counted by outcome (cheap to poll)

The core gives a state no meaning (`model`): a card's board does. A card on a board has a type (the one named, else the board's first)
and is born at the first state of its type's path; it enters another state only when its board admits it for its type
(`Boards.admit`), and takes another type only when its board admits that from where the card is (`Boards.retype`); the moves and the
types a card is shown are its board's judgement of each (`Boards.moves`, `Boards.retypes`), the same rules. A card on no board has no
type and takes any well-formed word. Each write reads what it decides on and writes in ONE transaction (BEGIN IMMEDIATE) under the ledger's lock, shared with the other
bricks wired on the same ledger."""

from __future__ import annotations

from collections.abc import Callable

from debussy.board import Boards, BoardView, checked_id, checked_state, checked_type
from debussy.card import model as d
from debussy.card.model import CardEntry, Entry
from debussy.card.store import CardStore
from debussy.card.views import (
    BoardTypes,
    CardColumn,
    CardDetail,
    CardLane,
    CardListing,
    CardsOnBoard,
    CardTypes,
    CardView,
    EntryView,
    NewCard,
    PlacedCard,
    TypeCount,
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
        type = checked_type(req.type) if req.type.strip() else ""
        if type and not board:
            raise invalid("TYPE", "une carte sans board n'a pas de type : posez-la sur un board")
        with self._lock, self._store.transaction():
            if board:
                type, first = self._boards.birth(board, type)
                if state and state != first:
                    raise invalid("STATE", f"une carte {type} du board {board} naît à {first}, pas à {state}")
                state = first
            at = self._clock()
            c = self._store.add_card(
                CardEntry(title, at, brief=req.brief.strip(), board=board, state=state, card_type=type, updated_at=at, requester=caller)
            )
            self._store.write(Entry(c.id, at, caller, "created", title))
            if type:
                self._store.write(Entry(c.id, at, caller, "type", type))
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
                    self._boards.admit(c.board, c.card_type, c.state, state)
                at = self._clock()
                self._store.set_state(c.id, state, at)
                self._store.write(Entry(c.id, at, caller, "state", state))
            return CardView.of(self._need(key))

    def set_type(self, key: str, to: str, caller: Caller = DIRECTOR) -> CardView:
        """The card's type becomes `to`: one its board declares, whose path holds the card's state (any, for a card off its type)."""
        type = checked_type(to)
        with self._lock, self._store.transaction():
            c = self._need(key)
            if c.archived_at is not None:
                raise refused("ARCHIVED", f"carte {c.id} archivée : son type ne change plus")
            if not c.board:
                raise invalid("TYPE", f"carte {c.id} sans board : elle n'a pas de type")
            if c.card_type != type:
                self._boards.retype(c.board, c.card_type, c.state, type)
                at = self._clock()
                self._store.set_type(c.id, type, at)
                self._store.write(Entry(c.id, at, caller, "type", type))
            return CardView.of(self._need(key))

    def archive(self, key: str, caller: Caller = DIRECTOR, reason: str = "") -> CardView:
        """Out of the default lists and off its board; the card and its journal are kept, and the journal says who archived it and why.
        Idempotent: the first archiving stays. Nothing is stopped: the sessions it owns stay its own."""
        with self._lock, self._store.transaction():
            c = self._need(key)
            if c.archived_at is None:
                at = self._clock()
                self._store.archive(c.id, at)
                self._store.write(Entry(c.id, at, caller, "archived", reason.strip()))
            return CardView.of(self._need(key))

    # ------------------------------------------------------------------------------------------------------------------- reads

    def get(self, key: str) -> CardDetail:
        with self._lock:
            c = self._need(key)
            live = bool(c.board) and c.archived_at is None
            return CardDetail(
                card=CardView.of(c),
                journal=[EntryView.of(e) for e in self._store.journal(c.id)],
                sessions=self._sessions.list(owner=f"card:{c.id}", archived=None).sessions,
                outcome=self._boards.outcome(c.board, c.state) if c.board else "",
                moves=self._boards.moves(c.board, c.card_type, c.state) if live else [],
                retypes=self._boards.retypes(c.board, c.card_type, c.state) if live else [],
            )

    def list(
        self,
        *,
        board: str = "",
        state: str = "",
        query: str = "",
        archived: bool | None = False,
        type: str = "",
        limit: int = 0,
        offset: int = 0,
    ) -> CardListing:
        """The cards, newest first, narrowed by what is given (`query`: a text searched in the title and the brief; `archived`: by
        default the cards not archived, True the archived ones, None all; `type`: a card type's id, with its `board`). A page: `limit` cards (0: all) after `offset` skipped;
        `total` says how many match, whatever the page."""
        if limit < 0 or offset < 0:
            raise invalid("PAGE", f"page invalide : limit et offset comptent des cartes, pas {limit}, {offset}")
        with self._lock:
            found = self._store.listed(board=board, state=state, query=query, archived=archived, type=type, limit=limit, offset=offset)
            total = self._store.counted(board=board, state=state, query=query, archived=archived, type=type)
            return CardListing(cards=[CardView.of(c) for c in found], total=total)

    def on_board(self, board: str) -> CardsOnBoard:
        """A board's cards not archived (the 500 newest), placed in its columns at their state, each with where it stands and the
        states it may be moved to and why its board refuses the others (`Boards.moves`, asked once per type and state); those off their
        type (its type gone from the board) or off its path (at a state it does not go through, or the board does not declare) are
        `strays`."""
        b = self._boards.get(board).board
        with self._lock:
            found = self._store.listed(board=b.id, limit=500)
            total = self._store.counted(board=b.id)
        moves = {k: self._boards.moves(b.id, *k) for k in {(c.card_type, c.state) for c in found}}
        states = {s.id: s for s in b.states}
        placed = {
            c.id: PlacedCard(
                card=CardView.of(c), outcome=states[c.state].outcome if c.state in states else "", moves=moves[c.card_type, c.state]
            )
            for c in found
        }
        at: dict[str, list[PlacedCard]] = {}
        for c in found:
            if _on_path(b, c):
                at.setdefault(c.state, []).append(placed[c.id])
        columns = [
            CardColumn(
                id=col.id,
                label=col.label,
                lanes=[CardLane(state=s, label=states[s].label, start=states[s].start, cards=at.get(s, [])) for s in col.states],
                count=sum(len(at.get(s, [])) for s in col.states),
            )
            for col in b.columns
        ]
        strays = [placed[c.id] for c in found if not _on_path(b, c)]
        return CardsOnBoard(board=b.id, columns=columns, strays=strays, total=total)

    def types(self) -> CardTypes:
        """Every board's card types, by board, each with its cards not archived counted by where they stand (in progress, success,
        failure: their board's judgement of their state); a card whose type its board no longer declares is `off_type`. Read from the
        ledger alone, in one grouped count: cheap enough to poll."""
        with self._lock:
            tally = self._store.tally()
        found = []
        for b in self._boards.active():
            ends = {s.id: s.outcome for s in b.states}
            counts = {t.id: {"in_progress": 0, "success": 0, "failure": 0} for t in b.types}
            off = 0
            for board, type, state, n in tally:
                if board != b.id:
                    continue
                if type not in counts:
                    off += n
                    continue
                counts[type][ends.get(state, "") or "in_progress"] += n
            types = [TypeCount(type=t, **counts[t.id]) for t in b.types]
            found.append(BoardTypes(board=b.id, name=b.name, types=types, off_type=off))
        return CardTypes(boards=found, unboarded=sum(n for board, _, _, n in tally if not board))

    def _need(self, key: str) -> CardEntry:
        c = self._store.card(d.key(key))
        if c is None:
            raise not_found("UNKNOWN", f"pas de carte {key!r}")
        return c


def _on_path(b: BoardView, c: CardEntry) -> bool:
    """Whether a card stands on its board where its type goes: its type declared, and its state on that type's path."""
    return any(t.id == c.card_type and c.state in t.states for t in b.types)
