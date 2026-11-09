"""views: the requests and the views of the Card brick, as pydantic models: what crosses its interface. The CLI prints them, the
gateway serves them as JSON, the console reads them through the types generated from the gateway's OpenAPI. A malformed request is a
`pydantic.ValidationError` (the edges make it exit 2, HTTP 422), before the brick is reached."""

from __future__ import annotations

from pydantic import BaseModel, Field

from debussy.board import DecisionView, MoveView
from debussy.card.model import CardEntry, EntryKind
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
            created_at=c.created_at,
            updated_at=c.updated_at,
            requester=key(c.requester),
            archived_at=c.archived_at,
        )


class JournalLine(View):
    """One line of a card's journal, as a person reads it (`journal.read`): when, who wrote it (`actor`, its key; `actor_name`, what a
    person reads), what kind, its text (a state's word, a title, the name a file was deposited with, a decision in words, a reason), the
    card it is about (its number, title and board) and the state the card was at once it was written (`state`, the one a `state` line
    enters; `state_label`, as its board names it now). An artifact's line has its type and the type's label on the board (its `id`
    fetches its file); a decision's has its id, its option, whether that option was green, and its note."""

    id: int
    at: str
    actor: str
    actor_name: str
    kind: EntryKind
    text: str = ""
    card: int
    card_title: str
    board: str = ""
    state: str = ""
    state_label: str = ""
    artifact: str = ""
    label: str = ""
    decision: str = ""
    option: str = ""
    green: bool = False
    note: str = ""


class JournalPage(View):
    """A journal read at a scope: a page of its lines, in the journal's order (oldest first), and whether older ones remain (`more`: the
    next page is `before` the first line's id)."""

    lines: list[JournalLine]
    more: bool = False


class Decide(BaseModel):
    """A decision taken on a card: a decision its board declares, one of its options, and a note (that option may ask for one)."""

    decision: str = Field(min_length=1)
    option: str = Field(min_length=1)
    note: str = ""


class ArtifactView(View):
    """A file deposited on a card (`journal.artifacts`): its place in the journal (`id`, what fetches it), its type and the type's label
    on the board, the name it was deposited with, when and by whom."""

    id: int
    type: str
    label: str
    name: str
    at: str
    actor: str


class DecisionTaken(View):
    """A decision taken on a card, as it was taken (`journal.taken`): the decision and the option (and in words, as the board named them
    then), whether that option was green, its note, when and by whom."""

    id: int
    decision: str
    option: str
    text: str
    green: bool = False
    note: str = ""
    at: str
    actor: str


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


class CardDetail(View):
    """A card, its journal (oldest first), the sessions it owns (newest first, archived ones too) and its orchestrator among them, its
    artifacts and the decisions taken on it (oldest first), and on a board each other state of it with why the board refuses it now
    (empty on no board: any word is a state) and the decisions it awaits."""

    card: CardView
    journal: list[JournalLine]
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
    """A card on its board, each other state of the board with why the board refuses it now (empty: the card may enter it), and the
    decisions it awaits (what the Director sees on the board without opening the card)."""

    card: CardView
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
