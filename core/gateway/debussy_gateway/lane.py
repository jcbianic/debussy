"""lane: the Lane brick over HTTP. Each route parses, calls `Lanes`, returns its view; the director is the caller.

GET    /lanes?board=&all=  the lanes not archived, newest first (all: the archived ones too); of one board, with its lane types (the
                           first is the default) and the lanes that can be where a new lane lands
POST   /lanes              {id, board, title, brief?, type?, destination?}  open a lane (201): the Director's act; 422 for an id that could
                           not name a branch or a type its board does not declare, 404 for a board or a destination that is none, 409
                           EXISTS, NO_TYPE (no lane type), DESTINATION (a lane of another board, one that lands in a lane, or an archived one)
GET    /lanes/{id}         one lane, archived or not: its journal, its type as its board declares it now, and where it can go
POST   /lanes/{id}/state   {to}  its state becomes `to` if its board admits it; 409 when it does not (the reason is the detail) and on an
                           archived lane, 422 for a word that is no state
POST   /lanes/{id}/archive {reason?}  out of the default lists, its state no longer changes, kept with its journal"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter
from pydantic import BaseModel

from debussy.build import Debussy
from debussy.kernel.caller import DIRECTOR
from debussy.lane import LaneDetail, LaneListing, LaneView, NewLane


class LaneTo(BaseModel):
    to: str


class LaneWhy(BaseModel):
    reason: str = ""


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(prefix="/lanes", tags=["lanes"])

    @r.get("", response_model=LaneListing)
    def list_lanes(board: str = "", all: bool = False) -> LaneListing:
        return bricks().lanes.list(board=board, include_archived=all)

    @r.post("", response_model=LaneView, status_code=201)
    def open_lane(body: NewLane) -> LaneView:
        return bricks().lanes.open(body, DIRECTOR)

    @r.get("/{id}", response_model=LaneDetail)
    def get_lane(id: str) -> LaneDetail:
        return bricks().lanes.get(id)

    @r.post("/{id}/state", response_model=LaneView)
    def set_lane_state(id: str, body: LaneTo) -> LaneView:
        return bricks().lanes.set_state(id, body.to, DIRECTOR)

    @r.post("/{id}/archive", response_model=LaneView)
    def archive_lane(id: str, body: LaneWhy | None = None) -> LaneView:
        return bricks().lanes.archive(id, DIRECTOR, body.reason if body else "")

    return r
