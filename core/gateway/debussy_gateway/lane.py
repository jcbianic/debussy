"""lane: the Lane brick over HTTP. Each route parses, calls `Lanes`, returns its view; the director is the caller.

GET    /lanes?board=&all=  the lanes not archived, newest first (all: the archived ones too); of one board, with its lane types (the
                           first is the default) and the lanes that can be where a new lane lands
POST   /lanes              {id, board, title, brief?, type?, destination?}  open a lane (201): the Director's act; 422 for an id that could
                           not name a branch or a type its board does not declare, 404 for a board or a destination that is none, 409
                           EXISTS, NO_TYPE (no lane type), DESTINATION (a lane of another board, one that lands in a lane, or an archived one)
GET    /lanes/{id}         one lane, archived or not: its journal, its type as its board declares it now, and where it can go
POST   /lanes/{id}/state   {to}  its state becomes `to` if its board admits it; 409 when it does not (the reason is the detail) and on an
                           archived lane, 422 for a word that is no state
POST   /lanes/{id}/join    {cards, move?}  cards of its board join it, all or none (the Director's act; 409 for a card of another board, an
                           archived one, one in another lane without `move`, or an archived lane; 404 for a card that is none; 422 for
                           none named): the cards it holds now, who was told of each
POST   /lanes/{id}/leave   {cards}  cards leave it (404 for one it does not hold)
GET    /lanes/{id}/cards   the cards it holds, placed in the columns of its board
POST   /lanes/{id}/tell    {text, files}  a message to the lane's orchestrator, born with it when it has none (404 NO_ORCHESTRATOR when its type
                           declares none, 422 for an empty text): what came of it (started, resumed, queued, held)
POST   /lanes/{id}/progress {text}  where the lane is, in one line, for its journal (409 on an archived lane, 422 for an empty or long one)
POST   /lanes/{id}/archive {reason?}  out of the default lists, its state no longer changes, kept with its journal"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter
from pydantic import BaseModel

from debussy.build import Debussy
from debussy.card import CardsOnBoard
from debussy.kernel.caller import DIRECTOR
from debussy.lane import LaneDetail, LaneLine, LaneListing, LaneRoster, LaneView, NewLane
from debussy.session import Told
from debussy_gateway.session import Upload


class LaneTo(BaseModel):
    to: str


class LaneCards(BaseModel):
    cards: list[int]
    move: bool = False


class LaneText(BaseModel):
    text: str


class LaneSay(BaseModel):
    text: str = ""
    files: list[Upload] = []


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

    @r.post("/{id}/join", response_model=LaneRoster)
    def join_lane(id: str, body: LaneCards) -> LaneRoster:
        return bricks().lanes.join(id, body.cards, DIRECTOR, body.move)

    @r.post("/{id}/leave", response_model=LaneRoster)
    def leave_lane(id: str, body: LaneCards) -> LaneRoster:
        return bricks().lanes.leave(id, body.cards, DIRECTOR)

    @r.get("/{id}/cards", response_model=CardsOnBoard)
    def lane_cards(id: str) -> CardsOnBoard:
        return bricks().lanes.cards(id)

    @r.post("/{id}/tell", response_model=Told)
    def tell_lane(id: str, body: LaneSay) -> Told:
        return bricks().lanes.tell(id, body.text, DIRECTOR, [f.attachment() for f in body.files])

    @r.post("/{id}/progress", response_model=LaneLine)
    def progress_lane(id: str, body: LaneText) -> LaneLine:
        return bricks().lanes.progress(id, body.text, DIRECTOR)

    @r.post("/{id}/archive", response_model=LaneView)
    def archive_lane(id: str, body: LaneWhy | None = None) -> LaneView:
        return bricks().lanes.archive(id, DIRECTOR, body.reason if body else "")

    return r
