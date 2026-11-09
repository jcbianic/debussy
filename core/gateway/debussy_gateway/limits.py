"""limits: the most a person may type where the console asks it, each brick's own numbers, served so the console never copies them.

GET  /limits    {session: {title}, board: {id}}: they do not change while Debussy runs, so the console reads them once

One route at the root, not one per brick: `/sessions/limits` or `/boards/limits` would hide a session or a board named `limits`."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter
from pydantic import Field

from debussy.board import BoardLimits
from debussy.build import Debussy
from debussy.kernel.views import View
from debussy.session import SessionLimits


class Limits(View):
    session: SessionLimits = Field(default_factory=SessionLimits)
    board: BoardLimits = Field(default_factory=BoardLimits)


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    del bricks  # constants of the bricks' packages: no brick is built for them
    r = APIRouter(tags=["limits"])

    @r.get("/limits", response_model=Limits)
    def limits() -> Limits:
        return Limits()

    return r
