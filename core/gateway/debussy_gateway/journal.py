"""journal: the module Journal over HTTP (ADR 0070). One route, which calls `Journal` and returns its page; the Director is the reader.

GET  /journal?scope=&actor=&state=&kind=&day=&before=&after=
                    a page of the lines at a scope, as a person reads them, oldest first, at most 500: `scope` is a card (`card:12`), a board
                    (`board:debussy`: its cards' lines and its own) or the instance (`*`: every card's and every board's). Without `day`,
                    `before` or `after`, the last day that has lines (a UTC day, `YYYY-MM-DD`); `day`, that day; `before`, the lines before
                    that place, back to the start of the day of the line that precedes it (the rest of a long day, or the day before); `after`,
                    those after it, to refresh. `actor`: only what that party wrote (`director`, a session's id, `engine:<entry>`); `state`:
                    only what was written at that state; `kind`, repeatable: only the lines of these kinds (a word each), the default day and
                    the places read among them. 422 SCOPE, PAGE, KIND; 404 for a card or a board that does not exist
GET  /journal/digest?scope=&days=
                    what a scope did over the last `days` UTC days (1 to 31, 7 by default), today's included: per day its lines by hour,
                    weight and role, the owners that moved, were judged and ended, the waits on the Director that began; per owner its course
                    and its waits; the waits open now. The filters of the page do not apply. 422 SCOPE, DAYS; 404 as above"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Query

from debussy.build import Debussy
from debussy.journal import Digest, Page
from debussy_gateway.lanes import Route


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(route_class=Route, tags=["journal"])

    @r.get("/journal", response_model=Page)
    def journal(
        scope: str = "",
        actor: str = "",
        state: str = "",
        kind: Annotated[list[str] | None, Query()] = None,
        day: str = "",
        before: int = 0,
        after: int = 0,
    ) -> Page:
        return bricks().journal.page(scope, actor=actor, state=state, kinds=kind or (), day=day, before=before, after=after)

    @r.get("/journal/digest", response_model=Digest)
    def digest(scope: str = "", days: int = 7) -> Digest:
        return bricks().journal.digest(scope, days=days)

    return r
