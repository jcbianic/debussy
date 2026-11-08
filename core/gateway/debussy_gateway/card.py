"""card: the Card brick over HTTP. Each route parses, calls `Cards`, returns its view; the director is the caller.

GET    /cards?board=&state=&q=&limit=&offset=   a page of cards, newest first (limit: 50, at most 200), and how many match
POST   /cards                                   {title, brief?, board?, state?}  create (201)
GET    /cards/board/{board}                     a board's cards in its columns, each with its moves: every other state, and why refused
GET    /cards/{id}                              one card: its journal, the sessions it owns, its moves on its board
POST   /cards/{id}/state                        {to}  its state becomes `to`, a word
DELETE /cards/{id}                              the card and its journal; 409 while a session is owned by it"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Query
from pydantic import BaseModel

from debussy.build import Debussy
from debussy.card import CardDetail, CardListing, CardsOnBoard, CardView, Deleted, NewCard
from debussy.kernel.caller import DIRECTOR


class To(BaseModel):
    to: str


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(prefix="/cards", tags=["cards"])

    @r.get("", response_model=CardListing)
    def list_cards(
        board: str = "", state: str = "", q: str = "", limit: int = Query(50, ge=0, le=200), offset: int = Query(0, ge=0)
    ) -> CardListing:
        return bricks().cards.list(board=board, state=state, query=q, limit=limit, offset=offset)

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

    @r.delete("/{id}", response_model=Deleted)
    def delete_card(id: str) -> Deleted:
        return bricks().cards.delete(id, DIRECTOR)

    return r
