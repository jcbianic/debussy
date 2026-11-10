"""lane: the Lane brick over HTTP. Each route parses, calls `Lanes`, returns its view; the director is the caller.

GET    /lanes?board=       the lanes, newest first; of one board, with its lane types (the first is the default) and the lanes that can
                           be where a new lane lands
POST   /lanes              {id, board, title, brief?, type?, destination?}  open a lane (201): the Director's act; 422 for an id that could
                           not name a branch or a type its board does not declare, 404 for a board or a destination that is none, 409
                           EXISTS, NO_TYPE (no lane type), DESTINATION (a lane of another board, or one that lands in a lane)
GET    /lanes/{id}         one lane: its journal, and its type as its board declares it now"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter

from debussy.build import Debussy
from debussy.kernel.caller import DIRECTOR
from debussy.lane import LaneDetail, LaneListing, LaneView, NewLane


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(prefix="/lanes", tags=["lanes"])

    @r.get("", response_model=LaneListing)
    def list_lanes(board: str = "") -> LaneListing:
        return bricks().lanes.list(board=board)

    @r.post("", response_model=LaneView, status_code=201)
    def open_lane(body: NewLane) -> LaneView:
        return bricks().lanes.open(body, DIRECTOR)

    @r.get("/{id}", response_model=LaneDetail)
    def get_lane(id: str) -> LaneDetail:
        return bricks().lanes.get(id)

    return r
