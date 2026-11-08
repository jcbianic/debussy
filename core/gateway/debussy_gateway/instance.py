"""instance: the instance Debussy runs for, over HTTP (ADR 0015). Not a brick: it reads what the composition root was given.

GET  /instance          {debussy: "0.0.0", instance: {folder, id, name, version, icon} | null}
GET  /instance/update   {running, latest, behind: [versions above the running one], up_to_date, source, checked_at}; 404 when
                        Debussy's repository does not answer"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter

from debussy.build import Debussy
from debussy.kernel.instance import About
from debussy.update import UpdateCheck


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(prefix="/instance", tags=["instance"])

    @r.get("", response_model=About)
    def show() -> About:
        return bricks().about()

    @r.get("/update", response_model=UpdateCheck)
    def check() -> UpdateCheck:
        return bricks().updates.check()

    return r
