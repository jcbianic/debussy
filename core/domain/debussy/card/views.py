"""views: the requests and the views of the Card brick, as pydantic models: what crosses its interface. The CLI prints them, the
gateway serves them as JSON, the console reads them through the types generated from the gateway's OpenAPI. A malformed request is a
`pydantic.ValidationError` (the edges make it exit 2, HTTP 422), before the brick is reached."""

from __future__ import annotations

from pydantic import BaseModel, Field

from debussy.board import DecisionView, MoveView
from debussy.card.model import Activity, CardEntry, Entry, EntryKind
from debussy.kernel.caller import key
from debussy.kernel.views import View
from debussy.session import SessionView


class NewCard(BaseModel):
    """What a card is created with. Its board is fixed then, and a card on a board is born in its first state; on no board, its state
    may be given (a word), or left for later."""

    title: str = Field(min_length=1)
    brief: str = ""  # what is asked, in free text
    board: str = ""  # the board it sits on, by id: it must exist
    state: str = ""  # its first state, a word; on a board, its first state (the default)


class CardView(View):
    id: int
    title: str
    brief: str = ""
    board: str = ""
    state: str = ""
    state_at: str = ""  # when it entered its state (empty: it has none)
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
            state=c.state,
            state_at=c.state_at,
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


class Decide(BaseModel):
    """A decision taken on a card: a decision its board declares, one of its options, and a note (that option may ask for one)."""

    decision: str = Field(min_length=1)
    option: str = Field(min_length=1)
    note: str = ""


class ArtifactView(View):
    """A file deposited on a card: its place in the journal (`id`, what fetches it), its type and the type's label on the board, the
    name it was deposited with, when and by whom."""

    id: int
    type: str
    label: str
    name: str
    at: str
    actor: str

    @classmethod
    def of(cls, e: Entry, label: str) -> ArtifactView:
        return cls(id=e.id or 0, type=e.data["type"], label=label, name=e.text, at=e.at, actor=key(e.actor))


class DecisionTaken(View):
    """A decision taken on a card, as it was taken: the decision and the option (and in words, as the board named them then), whether
    that option was green, its note, when and by whom."""

    id: int
    decision: str
    option: str
    text: str
    green: bool = False
    note: str = ""
    at: str
    actor: str

    @classmethod
    def of(cls, e: Entry) -> DecisionTaken:
        x = e.data
        return cls(
            id=e.id or 0,
            decision=x["decision"],
            option=x["option"],
            text=e.text,
            green=bool(x.get("green")),
            note=x.get("note", ""),
            at=e.at,
            actor=key(e.actor),
        )


class Decided(View):
    """A decision taken, and what its telling the card's orchestrator came to (`told`: started, resumed, queued, held; empty: not told,
    no orchestrator or it took the decision itself, or refused, `why` says why)."""

    taken: DecisionTaken
    told: str = ""
    why: str = ""


class ArtifactFile(View):
    """Where an artifact's file is kept, and the name it was deposited with: what the gateway serves."""

    path: str
    name: str


class CardActivity(View):
    """What a card is doing now (ADR 0022), computed by the brick, never kept: its activity (`word`), since when (`since`, a stamp),
    whether it has awaited the Director longer than its board allows (`late`), its orchestrator's name (empty: none), how many of
    its sessions and of their trees are in a run (`active`) and what they cost, the types of artifact deposited on it and how many of
    each, and its last progress and when it was said."""

    word: Activity
    since: str = ""
    late: bool = False
    orchestrator: str = ""
    active: int = 0
    cost_usd: float = 0.0
    deposited: dict[str, int] = {}
    progress: str = ""
    progress_at: str = ""


class CardDetail(View):
    """A card, its journal (oldest first), the sessions it owns (newest first, archived ones too) and its orchestrator among them, its
    artifacts and the decisions taken on it (oldest first), and on a board each other state of it with why the board refuses it now
    (empty on no board: any word is a state) and the decisions it awaits; and what it is doing now."""

    card: CardView
    activity: CardActivity
    journal: list[EntryView]
    sessions: list[SessionView]
    orchestrator: SessionView | None = None
    artifacts: list[ArtifactView] = []
    decisions: list[DecisionTaken] = []
    moves: list[MoveView] = []
    awaited: list[DecisionView] = []


class CardListing(View):
    cards: list[CardView]  # the page asked for, newest first
    total: int = 0  # how many cards match, whatever the page


class PlacedCard(View):
    """A card on its board, each other state of the board with why the board refuses it now (empty: the card may enter it), the
    decisions it awaits, and what it is doing now (what the Director sees on the board without opening the card)."""

    card: CardView
    activity: CardActivity
    moves: list[MoveView]
    awaited: list[DecisionView] = []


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
    """A board's cards in its columns, each at its state; `strays`: those at a state the board does not declare (or none)."""

    board: str
    columns: list[CardColumn]
    strays: list[PlacedCard] = []
    total: int = 0
