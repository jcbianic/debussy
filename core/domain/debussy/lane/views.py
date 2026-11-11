"""views: the requests and the views of the Lane brick, as pydantic models: what crosses its interface. The CLI prints them, the
gateway serves them as JSON, the console reads them through the types generated from the gateway's OpenAPI. A malformed request is a
`pydantic.ValidationError` (the edges make it exit 2, HTTP 422), before the brick is reached."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict

from pydantic import BaseModel, ConfigDict

from debussy.board import ActivityWord, CardTypeView, MoveView
from debussy.kernel.caller import key, shown
from debussy.kernel.views import View
from debussy.lane.model import Entry, LaneEntry
from debussy.session import SessionView


class NewLane(BaseModel):
    """What a lane is opened with, each text trimmed here, once. Its board and its type there are fixed then, and it is born in the
    first state of its type's path."""

    model_config = ConfigDict(str_strip_whitespace=True)

    id: str  # a word that names its branch (`1.8.0`), unique among lanes
    board: str  # the board it sits on, by id: it must exist, and declare a lane type
    title: str
    brief: str = ""  # what it covers, in words; it may start with no card
    type: str = ""  # its lane type, one its board declares; default: the board's first
    destination: str = ""  # the lane it lands in, one of its board's that lands in no lane; default: the trunk
    message: str = ""  # a first message for its orchestrator, which starts it; none: it starts with the first `tell`


class LaneView(View):
    """A lane as the Director reads it; an empty `destination` is the trunk (the default branch of its board's repository)."""

    id: str
    board: str
    type: str
    title: str
    brief: str = ""
    state: str
    state_label: str  # what its board calls the state now; the id as it is while its board's definition no longer reads
    destination: str = ""
    branch: str  # `<prefix>/<id>` in its board's repository, named when it was opened
    created_at: str
    archived_at: str | None = None  # set: archived, out of the default lists, its state no longer changing; its journal: by whom, why

    @classmethod
    def of(cls, lane: LaneEntry, labels: Mapping[str, str]) -> LaneView:
        """`labels`: what its board calls the states of its lanes (empty while its definition no longer reads: the id is shown)."""
        return cls(**asdict(lane), state_label=labels.get(lane.state, lane.state))


class LaneLine(View):
    """One line of a lane's journal: when, who wrote it (`actor`, its key; `actor_name`, what a person reads), what kind, its text."""

    id: int
    at: str
    actor: str
    actor_name: str
    kind: str
    text: str = ""

    @classmethod
    def of(cls, e: Entry, names: Mapping[str, str]) -> LaneLine:
        """`names`: the names of the sessions among its parties (`Sessions.names`)."""
        return cls(id=e.id or 0, at=e.at, actor=key(e.actor), actor_name=shown(e.actor, names), kind=e.kind, text=e.text)


class LaneActivity(View):
    """What a lane is doing now (ADR 0023, 0024 D14), computed by the brick, never kept, by the rule a card's activity follows (its
    board's `rules.lanes.doing`): the word, since when, whether it is late, its orchestrator (its session's id and name; empty: none),
    how many of its sessions and of their trees are in a run, what they cost, and its last progress and when it was said. What it awaits
    from the Director (decisions, questions, proposals) comes with the verbs that write them."""

    word: ActivityWord
    since: str = ""
    late: bool = False
    orchestrator: str = ""
    orchestrator_name: str = ""
    active: int = 0
    cost_usd: float = 0.0
    progress: str = ""
    progress_at: str = ""


class LaneDetail(View):
    """A lane, its journal (oldest first), its type as its board declares it now (none while its definition no longer reads) and where
    it can go: each other state of its board's lane cycle, with why the board refuses it now (`MoveView.refused`; empty: it admits it).
    An archived lane, or one whose board no longer reads, goes nowhere. Its sessions (newest first, archived ones too: those its
    orchestrator and its assignments own, and those it owns directly) and its orchestrator's current session among them; what it is doing."""

    lane: LaneView
    activity: LaneActivity
    sessions: list[SessionView] = []
    orchestrator: SessionView | None = None
    type: CardTypeView | None = None
    journal: list[LaneLine]
    moves: list[MoveView] = []
    cards: list[int] = []  # the numbers of the cards it holds, in the order they joined


class CardTold(View):
    """What came of telling a card's orchestrator of its entering or leaving a lane: `outcome` (empty: not told) and `why` (a refusal, a hold)."""

    card: int
    outcome: str = ""
    why: str = ""


class LaneRoster(View):
    """A lane after cards joined or left it: the numbers of the cards it holds now, and who was told of each card's coming or going."""

    lane: LaneView
    cards: list[int]
    told: list[CardTold] = []


class LaneListing(View):
    """The lanes, newest first. Those of one board come with what opening a lane there offers, which the brick computes: the board's lane
    types (the first is the default) and the lanes that can be where a new lane lands (empty for the lanes of every board)."""

    lanes: list[LaneView]
    types: list[CardTypeView] = []
    destinations: list[str] = []


class Woken(View):
    """What the lanes' pass did: the lanes whose orchestrator it told (one message each)."""

    told: list[str] = []
