"""plan: the Plan brick over HTTP. Each route calls `Plan` and returns its view.

GET  /plan?columns=&rows=&scope=   the plan at a cut (default: horizons, no rows, all): its columns, and the intakes still raw. Cheap: the
                                   ledger alone, the console reads it again when `/changes` says the ledger moved; 422 `CUT` for a cut it does not admit
POST /plan/ideas                   an idea typed in, a raw intake (201), no card is born
POST /plan/changes                 one decision on an intake (`key`, `change`): answers `Changed`, whose `before` undoes it; 422 for a refusal, 404 for an unknown intake"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter
from pydantic import BaseModel

from debussy.build import Debussy
from debussy.plan import Change, Changed, Cut, IntakeView, NewIdea, PlanView
from debussy_gateway.director import Who


class Decision(BaseModel):
    key: str
    change: Change


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(prefix="/plan", tags=["plan"])

    @r.get("", response_model=PlanView)
    def get_plan(columns: str = "horizon", rows: str = "none", scope: str = "all") -> PlanView:
        return bricks().plans.read(Cut(columns=columns, rows=rows, scope=scope))

    @r.post("/ideas", response_model=IntakeView, status_code=201)
    def create_idea(body: NewIdea, who: Who) -> IntakeView:
        return bricks().plans.create(body, who)

    @r.post("/changes", response_model=Changed)
    def change_plan(body: Decision, who: Who) -> Changed:
        return bricks().plans.set(body.key, body.change, who)

    return r
