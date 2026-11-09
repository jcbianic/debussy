"""instance: the instance Debussy runs for, over HTTP (ADR 0015). Not a brick: each route calls `Debussy.instance` (`debussy.instance`)
and returns its view. The director is the caller.

GET  /instance          {debussy: "0.0.0", checkout, commit: the checkout's (its short hash) | null, instance: {folder, id, name,
                        version, icon, product, dev, shortcuts: {command id: [keys]}, the console's shortcuts it chooses} | null,
                        runtime, updatable: the console may update this Debussy}
GET  /instance/icon     the file of the instance's icon (`icon` in its definition); 404 when none is declared or found
PUT  /instance/icon     the image as the body: the Director's new icon, written in the instance's folder and named in its
                        `debussy.toml` (a restart applies it when its name changed); the definition as the file says it now; 422 for
                        what is no image (PNG, JPEG, GIF, WebP, ICO, SVG) or weighs more than 512 Kio, 404 when Debussy runs bare
GET  /instance/favicon  the console's favicon, drawn from that icon (an SVG); 404 as the icon
GET  /instance/product  {product, reachable, why, checked_at}: whether the Product answers, checked now (a few seconds: the console
                        reads it when its page opens, not on a tick) and kept for /instance/upkeep; 404 without a Product
GET  /instance/update?fresh=
                        {running, latest, behind: [versions above the running one], up_to_date, source, checked_at}: the last
                        check (the gateway checks at start and then every few hours, `app.create_app(update_every=)`), or, with
                        fresh, one now (the console's « Vérifier »); 404 when Debussy's repository does not answer
GET  /instance/upkeep   {sessions: the instance's sessions, newest first, defined: the definition as its file
                        says it now | null, problem, changed: it differs from the one Debussy runs with, changes: the fields that differ,
                        restarting / updating: asked and not done yet, last: how the last restart or update went, paused, product: the
                        Product's last check, attention: what waits for the Director, the most pressing first, each with its act}
POST /instance/sessions {text}  a new session of the instance (in its folder, its first message the brief then the text, which
                        may be empty); the Director then speaks to it on its session page; 404 when Debussy runs bare
POST /instance/restart  ask the `debussy start` that runs to restart, for the definition to be read again (202); 422 while the
                        definition does not read, 404 when Debussy runs bare
POST /instance/update   ask the `debussy start` that runs to update Debussy's checkout (pull, sync) and run again on the new code
                        (202); 409 for an installed Debussy (its update moves its pin), 404 when Debussy runs bare"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Body, Query
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from debussy.build import Debussy
from debussy.instance import About, ProductCheck, Restart, UpdateCheck, UpkeepState
from debussy.kernel.instance import Instance
from debussy.session import Told

# An icon is shown, never run: opened on its own, an SVG of the instance's folder runs no script in the console's origin.
SHOWN = {"Cache-Control": "no-cache", "Content-Security-Policy": "default-src 'none'; img-src data:; style-src 'unsafe-inline'; sandbox"}


class Say(BaseModel):
    text: str = ""  # may be empty: the brief is said anyway


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(prefix="/instance", tags=["instance"])

    @r.get("", response_model=About)
    def show() -> About:
        return bricks().instance.about()

    @r.get("/icon", response_class=FileResponse, responses={200: {"content": {"image/*": {}}}})
    def icon() -> FileResponse:
        return FileResponse(bricks().instance.icon(), headers=SHOWN)

    @r.put("/icon", response_model=Instance)
    def set_icon(content: bytes = Body(media_type="image/*")) -> Instance:
        return bricks().instance.set_icon(content)

    @r.get("/favicon", response_class=Response, responses={200: {"content": {"image/svg+xml": {}}}})
    def favicon() -> Response:
        return Response(bricks().instance.favicon(), media_type="image/svg+xml", headers=SHOWN)

    @r.get("/product", response_model=ProductCheck)
    def product() -> ProductCheck:
        return bricks().instance.product()

    @r.get("/update", response_model=UpdateCheck)
    def check(fresh: bool = Query(False)) -> UpdateCheck:
        keeper = bricks().instance
        return keeper.check() if fresh else keeper.known()

    @r.get("/upkeep", response_model=UpkeepState)
    def upkeep() -> UpkeepState:
        return bricks().instance.state()

    @r.post("/sessions", response_model=Told)
    def start(body: Say) -> Told:
        return bricks().instance.start(body.text)

    @r.post("/restart", response_model=Restart, status_code=202)
    def restart() -> Restart:
        return bricks().instance.restart()

    @r.post("/update", response_model=Restart, status_code=202)
    def update() -> Restart:
        return bricks().instance.update()

    return r
