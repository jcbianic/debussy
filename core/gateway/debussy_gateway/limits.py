"""limits: the most a person may type where the console asks it, each brick's own numbers, served so the console never copies them.

GET  /limits    {session: {title}, board: {id}, extensions: {<name>: {…}}}: they do not change while Debussy runs, so the console reads them once

One route at the root, not one per brick: `/sessions/limits` or `/boards/limits` would hide a session or a board named `limits`."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter
from pydantic import Field

from debussy.board import BoardLimits
from debussy.build import Debussy
from debussy.kernel.views import View
from debussy.session import SessionLimits
from debussy_gateway.extension import Edges
from debussy_gateway.lanes import Route


class Limits(View):
    session: SessionLimits = Field(default_factory=SessionLimits)
    board: BoardLimits = Field(default_factory=BoardLimits)
    extensions: dict[str, dict[str, int]] = Field(default_factory=dict)  # each loaded extension's own, by its name


def router(bricks: Callable[[], Debussy], edges: Edges) -> APIRouter:
    r = APIRouter(route_class=Route, tags=["limits"])

    @r.get("/limits", response_model=Limits)
    def limits() -> Limits:
        return Limits(extensions=edges.limits(bricks()))

    return r
