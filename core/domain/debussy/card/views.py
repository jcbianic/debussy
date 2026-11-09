"""views: the requests and the views of the Card brick, as pydantic models: what crosses its interface. The CLI prints them, the
gateway serves them as JSON, the console reads them through the types generated from the gateway's OpenAPI. A malformed request is a
`pydantic.ValidationError` (the edges make it exit 2, HTTP 422), before the brick is reached."""

from __future__ import annotations

from pydantic import BaseModel, Field

from debussy.board import MoveView, Outcome, RetypeView, TypeView
from debussy.card.model import CardEntry, Entry, EntryKind
from debussy.kernel.caller import key
from debussy.kernel.views import View
from debussy.session import SessionView


class NewCard(BaseModel):
    """What a card is created with. Its board is fixed then; on a board, its type (one the board declares; default: its first) and it
    is born at the first state of that type's path; on no board, it has no type, and its state may be given (a word), or left for
    later."""

    title: str = Field(min_length=1)
    brief: str = ""  # what is asked, in free text
    board: str = ""  # the board it sits on, by id: it must exist
    type: str = ""  # its type, one of its board's; default: the board's first
    state: str = ""  # its first state, a word; on a board, its first state (the default)


class CardView(View):
    id: int
    title: str
    brief: str = ""
    board: str = ""
    type: str = ""  # its type, one of its board's; empty: none (on no board, or born before types)
    state: str = ""
    created_at: str
    updated_at: str
    requester: str = "director"
    archived_at: str | None = None  # set: archived, out of the default lists and off its board; its journal says by whom and why

    @classmethod
    def of(cls, c: CardEntry) -> CardView:
        return cls(
            id=c.id,
            title=c.title,
            brief=c.brief,
            board=c.board,
            type=c.card_type,
            state=c.state,
            created_at=c.created_at,
            updated_at=c.updated_at,
            requester=key(c.requester),
            archived_at=c.archived_at,
        )


class EntryView(View):
    id: int | None
    at: str
    actor: str
    kind: EntryKind
    text: str = ""

    @classmethod
    def of(cls, e: Entry) -> EntryView:
        return cls(id=e.id, at=e.at, actor=key(e.actor), kind=e.kind, text=e.text)


class CardDetail(View):
    """A card, its journal (oldest first), the sessions it owns (newest first, archived ones too), and on a board: where it stands
    (`outcome`, its board's judgement of its state), each other state with why the board refuses it now, and each other type with why
    the board refuses it now (empty on no board: any word is a state, and a card has no type)."""

    card: CardView
    journal: list[EntryView]
    sessions: list[SessionView]
    outcome: Outcome = ""
    moves: list[MoveView] = []
    retypes: list[RetypeView] = []


class CardListing(View):
    cards: list[CardView]  # the page asked for, newest first
    total: int = 0  # how many cards match, whatever the page


class PlacedCard(View):
    """A card on its board, where it stands (`outcome`), and each other state of the board with why the board refuses it now (empty:
    the card may enter it)."""

    card: CardView
    outcome: Outcome = ""
    moves: list[MoveView]


class CardLane(View):
    """A state of the board and the cards at it, newest first."""

    state: str
    label: str
    start: bool = False
    cards: list[PlacedCard]


class CardColumn(View):
    id: str
    label: str
    lanes: list[CardLane]
    count: int = 0  # the cards in its lanes


class CardsOnBoard(View):
    """A board's cards in its columns, each at its state; `strays`: those at a state off their type's path (or that the board does not
    declare, or none), and those whose type the board no longer declares."""

    board: str
    columns: list[CardColumn]
    strays: list[PlacedCard] = []
    total: int = 0


class TypeCount(View):
    """A card type of a board, and how many of its cards not archived are in progress, finished with success, with failure."""

    type: TypeView
    in_progress: int = 0
    success: int = 0
    failure: int = 0


class BoardTypes(View):
    """A board's card types, each with its cards counted; `off_type`: its cards whose type it no longer declares (or none)."""

    board: str
    name: str
    types: list[TypeCount] = []
    off_type: int = 0


class CardTypes(View):
    """The card types of every board, by board, each with its cards counted by outcome; `unboarded`: the cards on no board."""

    boards: list[BoardTypes] = []
    unboarded: int = 0
