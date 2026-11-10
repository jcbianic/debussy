"""views: the requests and the views of the Lane brick, as pydantic models: what crosses its interface. The CLI prints them, the
gateway serves them as JSON, the console reads them through the types generated from the gateway's OpenAPI. A malformed request is a
`pydantic.ValidationError` (the edges make it exit 2, HTTP 422), before the brick is reached."""

from __future__ import annotations

from collections.abc import Mapping

from pydantic import BaseModel, ConfigDict

from debussy.board import CardTypeView
from debussy.kernel.caller import key, shown
from debussy.kernel.views import View
from debussy.lane.model import Entry, LaneEntry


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


class LaneView(View):
    """A lane as the Director reads it; an empty `destination` is the trunk (the default branch of its board's repository)."""

    id: str
    board: str
    type: str
    title: str
    brief: str = ""
    state: str
    destination: str = ""
    branch: str  # `<prefix>/<id>` in its board's repository, named when it was opened
    created_at: str

    @classmethod
    def of(cls, lane: LaneEntry) -> LaneView:
        return cls.model_validate(lane)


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


class LaneDetail(View):
    """A lane, its journal (oldest first), and its type as its board declares it now (none while its definition no longer reads)."""

    lane: LaneView
    type: CardTypeView | None = None
    journal: list[LaneLine]


class LaneListing(View):
    """The lanes, newest first. Those of one board come with what opening a lane there offers, which the brick computes: the board's lane
    types (the first is the default) and the lanes that can be where a new lane lands (empty for the lanes of every board)."""

    lanes: list[LaneView]
    types: list[CardTypeView] = []
    destinations: list[str] = []
