"""card: the Card brick over HTTP. Each route parses, calls `Cards`, returns its view; the director is the caller.

GET    /cards?board=&state=&q=&archived=&all=&limit=&offset=
                                                 a page of cards not archived (archived: the archived ones only; all: every card),
                                                 newest first (limit: 50, at most 200), and how many match
POST   /cards                                   {title, brief?, board?, state?}  create (201)
GET    /cards/board/{board}                     a board's cards not archived in its columns, each with its moves: every other state, and
                                                 why refused
GET    /cards/{id}                              one card, archived or not: its journal, the sessions it owns, its moves on its board
POST   /cards/{id}/state                        {to}  its state becomes `to`, a word; 409 on an archived card
POST   /cards/{id}/archive                      {reason?}  out of the default lists and off its board, kept with its journal
POST   /cards/{id}/unarchive                    {reason?}  back in the lists and on its board, at its state, which may change again"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Query
from pydantic import BaseModel

from debussy.build import Debussy
from debussy.card import CardDetail, CardListing, CardsOnBoard, CardView, NewCard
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
        state: str = "",
        q: str = "",
        archived: bool = False,
        all: bool = False,
        limit: int = Query(50, ge=0, le=200),
        offset: int = Query(0, ge=0),
    ) -> CardListing:
        return bricks().cards.list(board=board, state=state, query=q, archived=None if all else archived, limit=limit, offset=offset)

    @r.post("", response_model=CardView, status_code=201)
    def create_card(body: NewCard) -> CardView:
        return bricks().cards.create(body, DIRECTOR)

    @r.get("/board/{board}", response_model=CardsOnBoard)
    def cards_on_board(board: str) -> CardsOnBoard:
        return bricks().cards.on_board(board)

    @r.get("/{id}", response_model=CardDetail)
    def get_card(id: str) -> CardDetail:
        return bricks().cards.get(id)

    @r.post("/{id}/state", response_model=CardView)
    def set_card_state(id: str, body: To) -> CardView:
        return bricks().cards.set_state(id, body.to, DIRECTOR)

    @r.post("/{id}/archive", response_model=CardView)
    def archive_card(id: str, body: CardWhy | None = None) -> CardView:
        return bricks().cards.archive(id, DIRECTOR, body.reason if body else "")

    @r.post("/{id}/unarchive", response_model=CardView)
    def unarchive_card(id: str, body: CardWhy | None = None) -> CardView:
        return bricks().cards.unarchive(id, DIRECTOR, body.reason if body else "")

    return r
