"""instance: the instance Debussy runs for, over HTTP (ADR 0015). Not a brick: it reads what the composition root was given.

GET  /instance   {debussy: "0.0.0", instance: {folder, id, name, version, icon} | null}"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter

from debussy.build import Debussy
from debussy.kernel.instance import About


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(prefix="/instance", tags=["instance"])

    @r.get("", response_model=About)
    def show() -> About:
        return bricks().about()

    return r
