"""views: the requests and the views of the Board brick, as pydantic models: what crosses its interface. The CLI prints them, the
gateway serves them as JSON, the console mirrors them (`core/console/layers/board/app/utils/boards.ts`). A malformed request is a
`pydantic.ValidationError` (the edges make it exit 2, HTTP 422), before the brick is reached."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from debussy.board import model as d
from debussy.board.store import BoardEntry
from debussy.kernel.caller import key
from debussy.kernel.views import View
from debussy.session import SessionView

type FileStatus = Literal["same", "changed", "invalid", "missing"]


class NewBoard(BaseModel):
    """What the Director asks for a new board: its id (its file's name, fixed), its name, what it is for, in free text, the repository
    its cards move forward and the path of its clone on this machine. A session writes its file in the instance's repository from
    that."""

    id: str = Field(min_length=1)
    name: str = ""  # default: the id
    brief: str = ""  # what the board is for: its states, what it takes to enter them… in the Director's words
    repository: str = ""  # owner/name; default: the instance's Product
    clone: str = ""  # an absolute path; default: Debussy clones the repository in the instance's runtime (<runtime>/clones/<id>)


class Designate(BaseModel):
    """The path designated for a board's clone, absolute; "" designates none (Debussy's clone, in the instance's runtime)."""

    path: str = ""


class NewType(BaseModel):
    """A card type the Director asks of a board: its id (a word), its label, and what it is for, in free text. The board's author
    session writes it in the board's file from that."""

    id: str = Field(min_length=1)
    label: str = ""  # default: the id
    brief: str = ""  # what the type is for, its path… in the Director's words


class StateView(View):
    id: str
    label: str
    start: bool = False  # a card of some type is born here
    sources: list[str] | None = None  # `from`: the states a card may come from; None: any
    outcome: d.Outcome = ""  # a card here has finished: "success" or "failure"

    @classmethod
    def of(cls, s: d.State, births: set[str]) -> StateView:
        sources = list(s.sources) if s.sources is not None else None
        return cls(id=s.id, label=s.label, start=s.id in births, sources=sources, outcome=s.outcome)


class TypeView(View):
    """A card type of the board: its path (a card is born in its first state), the `from` it gives some of them in place of the
    board's, and the states where its cards finish, a success or a failure."""

    id: str
    label: str
    description: str = ""
    states: list[str]
    birth: str
    sources: dict[str, list[str]] = {}  # its own `from`, by state; the others keep the board's, kept to the path
    success: list[str] = []
    failure: list[str] = []

    @classmethod
    def of(cls, t: d.CardType, x: d.Definition) -> TypeView:
        ends = {s.id: s.outcome for s in x.states if s.id in t.states}
        return cls(
            id=t.id,
            label=t.label,
            description=t.description,
            states=list(t.states),
            birth=t.birth,
            sources={s: list(w) for s, w in t.sources},
            success=[s for s, o in ends.items() if o == "success"],
            failure=[s for s, o in ends.items() if o == "failure"],
        )


class RetypeView(View):
    """A type a card may be given, and why its board refuses it now (`refused`, in words; empty: admitted), judged once by the board
    (`model.retype`)."""

    type: str
    label: str
    refused: str = ""


class MoveView(View):
    """A state a card may be moved to on its board, and why its board refuses it now (`refused`, in words; empty: admitted). The
    board judges it once (`model.admit`); the card carries it, the console draws a refused move disabled with its reason."""

    state: str
    label: str
    refused: str = ""


class ColumnView(View):
    id: str
    label: str
    states: list[str]


class ArtifactTypeView(View):
    id: str
    label: str


class MasterView(View):
    model: str = ""
    instructions: str = ""


class BoardView(View):
    """A board: who made it and when, and its active definition as the core reads it."""

    id: str
    name: str
    description: str = ""
    created_at: str
    updated_at: str
    requester: str = "director"
    states: list[StateView]
    columns: list[ColumnView]
    types: list[TypeView] = []  # the first is the home type; none: the board takes no card
    artifacts: list[ArtifactTypeView] = []
    master: MasterView = MasterView()
    repository: str = ""  # owner/name: its file's, or the instance's Product; empty: neither names one
    product: bool = False  # the repository is the instance's Product (its file names none)
    problem: str = ""  # the active definition no longer reads (the grammar changed): why; the board takes no card and moves none

    @classmethod
    def of(cls, b: BoardEntry, x: d.Definition, product: str = "", problem: str = "") -> BoardView:
        return cls(
            id=b.id,
            name=x.name,
            description=x.description,
            created_at=b.created_at,
            updated_at=b.updated_at,
            requester=key(b.requester),
            states=[StateView.of(s, x.births()) for s in x.states],
            columns=[ColumnView(id=c.id, label=c.label, states=list(c.states)) for c in x.columns],
            types=[TypeView.of(t, x) for t in x.types],
            artifacts=[ArtifactTypeView(id=a.id, label=a.label) for a in x.artifacts],
            master=MasterView(model=x.master.model, instructions=x.master.instructions),
            repository=x.repository or product,
            product=not x.repository and bool(product),
            problem=problem,
        )


class CloneView(View):
    """The board's clone on this machine: where it is (the path designated, or Debussy's in the instance's runtime; empty without an
    instance), whether that path was designated, and whether a git clone is there."""

    path: str
    designated: bool = False
    present: bool = False


class FileView(View):
    """The board's file beside its active definition: `same`, `changed` (valid, adopted at the engine's next pass), `invalid` (the
    board stays on its active definition; `problem` says why), `missing`."""

    path: str
    status: FileStatus
    problem: str = ""
    text: str = ""  # what the file holds ("" when missing)


class BoardDetail(View):
    """A board, the text of its active definition, its file, and the sessions it owns (newest first, archived ones too), its master
    among them."""

    board: BoardView
    definition: str
    file: FileView
    clone: CloneView
    master: SessionView | None = None
    sessions: list[SessionView] = []


class Unloaded(View):
    """A file of the boards' folder that is no board yet: its definition is invalid (`problem`), or its name is no board's id."""

    id: str
    path: str
    problem: str


class Pending(View):
    """A board being created: the session writing its file (role `board-author`), until the pass registers it."""

    id: str
    session: str  # the author session's name
    status: str


class BoardListing(View):
    boards: list[BoardView]  # the page asked for, by id
    total: int = 0  # how many boards match, whatever the page
    unloaded: list[Unloaded] = []
    pending: list[Pending] = []


class Checked(View):
    """A definition that reads as a board: its name, its states, in order, and its card types."""

    name: str
    states: list[str]
    types: list[str] = []


class Synced(View):
    """What the pass did with the boards' files: the boards it registered (a new valid file) and those whose definition it adopted."""

    registered: list[str] = []
    adopted: list[str] = []
