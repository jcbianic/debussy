"""instance: the instance Debussy runs for, over HTTP (ADR 0015). Not a brick: each route calls `Debussy.instance` (`debussy.instance`)
and returns its view. The director is the caller.

GET  /instance          {debussy: "0.0.0", instance: {folder, id, name, version, icon, product} | null}
GET  /instance/update?fresh=
                        {running, latest, behind: [versions above the running one], up_to_date, source, checked_at}: the last
                        check (the gateway checks at start and then every few hours, `app.create_app(update_every=)`), or, with
                        fresh, one now (the console's « Vérifier »); 404 when Debussy's repository does not answer
GET  /instance/upkeep   {session: the instance's session | null, defined: the definition as its file says it now | null, problem,
                        changed: it differs from the one Debussy runs with, restarting: a restart is asked and not done yet}
POST /instance/session  {text}  to the instance's session, started the first time (in the instance's folder, with its brief: then
                        the text may be empty); 404 when Debussy runs bare
POST /instance/restart  ask the `debussy start` that runs to restart, for the definition to be read again (202); 422 while the
                        definition does not read, 404 when Debussy runs bare
POST /instance/update   ask the `debussy start` that runs to update Debussy's checkout (pull, sync) and run again on the new code
                        (202); 409 for an installed Debussy (its update moves its pin), 404 when Debussy runs bare"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Query
from pydantic import BaseModel

from debussy.build import Debussy
from debussy.instance import About, Restart, UpdateCheck, UpkeepState
from debussy.session import Told


class Say(BaseModel):
    text: str = ""  # may be empty the first time: the brief is said anyway


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(prefix="/instance", tags=["instance"])

    @r.get("", response_model=About)
    def show() -> About:
        return bricks().instance.about()

    @r.get("/update", response_model=UpdateCheck)
    def check(fresh: bool = Query(False)) -> UpdateCheck:
        keeper = bricks().instance
        return keeper.check() if fresh else keeper.known()

    @r.get("/upkeep", response_model=UpkeepState)
    def upkeep() -> UpkeepState:
        return bricks().instance.state()

    @r.post("/session", response_model=Told)
    def tell(body: Say) -> Told:
        return bricks().instance.tell(body.text)

    @r.post("/restart", response_model=Restart, status_code=202)
    def restart() -> Restart:
        return bricks().instance.restart()

    @r.post("/update", response_model=Restart, status_code=202)
    def update() -> Restart:
        return bricks().instance.update()

    return r
