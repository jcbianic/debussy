"""views: the requests and the views of the Card brick, as pydantic models: what crosses its interface. The CLI prints them, the
gateway serves them as JSON, the console mirrors them (`core/console/layers/card/app/utils/cards.ts`). A malformed request is a
`pydantic.ValidationError` (the edges make it exit 2, HTTP 422), before the brick is reached."""

from __future__ import annotations

from pydantic import BaseModel, Field

from debussy.card import model as d
from debussy.card.model import CardEntry, Entry, EntryKind
from debussy.session import SessionView


class NewCard(BaseModel):
    """What a card is created with. Its board is fixed then, and a card on a board is born in its first state; on no board, its state
    may be given (a word), or left for later."""

    title: str = Field(min_length=1)
    brief: str = ""  # what is asked, in free text
    board: str = ""  # the board it sits on, by id: it must exist
    state: str = ""  # its first state, a word; on a board, its first state (the default)


class CardView(BaseModel):
    id: int
    title: str
    brief: str = ""
    board: str = ""
    state: str = ""
    created_at: str
    updated_at: str
    requester: str = "director"

    @classmethod
    def of(cls, c: CardEntry) -> CardView:
        return cls(
            id=c.id,
            title=c.title,
            brief=c.brief,
            board=c.board,
            state=c.state,
            created_at=c.created_at,
            updated_at=c.updated_at,
            requester=d.label(c.requester),
        )


class EntryView(BaseModel):
    id: int | None
    at: str
    actor: str
    kind: EntryKind
    text: str = ""

    @classmethod
    def of(cls, e: Entry) -> EntryView:
        return cls(id=e.id, at=e.at, actor=d.label(e.actor), kind=e.kind, text=e.text)


class CardDetail(BaseModel):
    """A card, its journal (oldest first), and the sessions it owns (newest first, archived ones too)."""

    card: CardView
    journal: list[EntryView]
    sessions: list[SessionView]


class CardListing(BaseModel):
    cards: list[CardView]  # the page asked for, newest first
    total: int = 0  # how many cards match, whatever the page


class Deleted(BaseModel):
    id: int
    title: str
