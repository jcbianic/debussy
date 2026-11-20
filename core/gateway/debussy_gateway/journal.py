"""journal: the module Journal over HTTP (ADR 0070). One route, which calls `Journal` and returns its page; the Director is the reader.

GET  /journal?scope=&actor=&state=&day=&before=&after=
                    a page of the lines at a scope, as a person reads them, oldest first, at most 500: `scope` is a card (`card:12`), a board
                    (`board:debussy`: its cards' lines and its own) or the instance (`*`: every card's and every board's). Without `day`,
                    `before` or `after`, the last day that has lines (a UTC day, `YYYY-MM-DD`); `day`, that day; `before`, the lines before
                    that place, back to the start of the day of the line that precedes it (the rest of a long day, or the day before); `after`,
                    those after it, to refresh. `actor`: only what that party wrote (`director`, a session's id, `engine:<entry>`); `state`:
                    only what was written at that state. 422 SCOPE, PAGE; 404 for a card or a board that does not exist"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter

from debussy.build import Debussy
from debussy.journal import Page


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(tags=["journal"])

    @r.get("/journal", response_model=Page)
    def journal(scope: str = "", actor: str = "", state: str = "", day: str = "", before: int = 0, after: int = 0) -> Page:
        return bricks().journal.page(scope, actor=actor, state=state, day=day, before=before, after=after)

    return r
