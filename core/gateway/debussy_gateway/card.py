"""card: the Card brick over HTTP. Each route parses, calls `Cards`, returns its view; the director is the caller.

GET    /cards?board=&type=&state=&q=&all=&limit=&offset=   a page of cards not archived (all: archived ones too), newest first
                                                 (limit: 50, at most 200), and how many match
GET    /cards/types                             every board's card types, each with its cards not archived counted by outcome
POST   /cards                                   {title, brief?, board?, type?, state?}  create (201)
GET    /cards/board/{board}                     a board's cards not archived in its columns, each with its moves: every other state, and
                                                 why refused
GET    /cards/{id}                              one card, archived or not: its journal, the sessions it owns, its moves on its board
POST   /cards/{id}/state                        {to}  its state becomes `to`, a word; 409 on an archived card
POST   /cards/{id}/type                         {to}  its type becomes `to`, one of its board's whose path holds its state; 409 otherwise
POST   /cards/{id}/archive                      {reason?}  out of the default lists and off its board, kept with its journal"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Query
from pydantic import BaseModel

from debussy.build import Debussy
from debussy.card import CardDetail, CardListing, CardsOnBoard, CardTypes, CardView, NewCard
from debussy.kernel.caller import DIRECTOR


class To(BaseModel):
    to: str


class CardWhy(BaseModel):
    reason: str = ""


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(prefix="/cards", tags=["cards"])

    @r.get("", response_model=CardListing)
    def list_cards(
        board: str = "",
        type: str = "",
        state: str = "",
        q: str = "",
        all: bool = False,
        limit: int = Query(50, ge=0, le=200),
        offset: int = Query(0, ge=0),
    ) -> CardListing:
        archived = None if all else False
        return bricks().cards.list(board=board, type=type, state=state, query=q, archived=archived, limit=limit, offset=offset)

    @r.post("", response_model=CardView, status_code=201)
    def create_card(body: NewCard) -> CardView:
        return bricks().cards.create(body, DIRECTOR)

    @r.get("/types", response_model=CardTypes)
    def card_types() -> CardTypes:
        return bricks().cards.types()

    @r.get("/board/{board}", response_model=CardsOnBoard)
    def cards_on_board(board: str) -> CardsOnBoard:
        return bricks().cards.on_board(board)

    @r.get("/{id}", response_model=CardDetail)
    def get_card(id: str) -> CardDetail:
        return bricks().cards.get(id)

    @r.post("/{id}/state", response_model=CardView)
    def set_card_state(id: str, body: To) -> CardView:
        return bricks().cards.set_state(id, body.to, DIRECTOR)

    @r.post("/{id}/type", response_model=CardView)
    def set_card_type(id: str, body: To) -> CardView:
        return bricks().cards.set_type(id, body.to, DIRECTOR)

    @r.post("/{id}/archive", response_model=CardView)
    def archive_card(id: str, body: CardWhy | None = None) -> CardView:
        return bricks().cards.archive(id, DIRECTOR, body.reason if body else "")

    return r
