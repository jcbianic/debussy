"""app: the gateway, assembled. It knows the bricks only by their routers; it holds no rule.

    GET  /health
    /director       the Director's key: whether a request presents it, and its cookie set when it is given (director.py, ADR 0023)
    /instance…      which Debussy runs, for which instance, the newer versions published, its session and its restart (instance.py, ADR 0015)
    /sessions/…     the Session brick (session.py)
    /boards/…       the Board brick (board.py)
    /cards/…        the Card brick (card.py)
    /host…          the Host brick: the machine now, and its history (host.py)
    GET  /limits    the most a person may type where the console asks it, each brick's (limits.py)
    /account…       the Claude Code account the sessions run under: its login, its logout (account.py)

The director is the caller of every route, and whoever presents the Director's key (`key`) alone reaches one: to anyone else,
every route but /health and /director answers 401 (`director.opens`). A refusal (`kernel.errors.DomainError`) becomes HTTP in one
place, `STATUS`: not found 404, invalid 422, refused 409, with `detail` = "CODE: why". A background pass (`Debussy.sweep`, every
`sweep_every` seconds) settles runs and delivers what waits, so the console needs no other tick. Another checks Debussy's published
versions at start and then every `update_every` seconds (6 h), so the console knows at once when the instance lags (`GET
/instance/update`)."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
from collections.abc import AsyncIterator, Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from debussy.build import Debussy, build
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.settings import Settings
from debussy_gateway import account, board, card, director, host, instance, limits, session

STATUS = {Kind.NOT_FOUND: 404, Kind.INVALID: 422, Kind.REFUSED: 409}
ROUTERS = (
    instance.router,
    session.router,
    board.router,
    card.router,
    host.router,
    limits.router,
    account.router,
)  # one per brick, the instance's, the limits' and the account's: a function of `() -> Debussy` that returns an APIRouter


def create_app(
    debussy: Debussy | None = None, *, key: str | None = None, sweep_every: float = 2.0, update_every: float = 6 * 3600
) -> FastAPI:
    """The gateway. `key`: the Director's key it asks of whoever reaches it (`main` reads it from the runtime); None, it asks none,
    as for the tests that speak to it directly."""
    holder: dict[str, Debussy] = {}

    def bricks() -> Debussy:  # built on first use, so importing the app opens no file
        if "d" not in holder:
            holder["d"] = debussy or build()
        return holder["d"]

    async def pass_loop() -> None:
        while True:
            await asyncio.sleep(sweep_every)
            try:
                await asyncio.to_thread(bricks().sweep)
            except Exception:  # a pass that fails is logged, and the next one tries again
                logging.getLogger("debussy.gateway").exception("the engine's pass failed")

    async def update_loop() -> None:  # Debussy's published versions, checked at start and then every `update_every` seconds
        while True:
            try:
                await asyncio.to_thread(bricks().instance.check)
            except Exception:  # Debussy's repository unreachable: the last check stays, the next one tries again
                logging.getLogger("debussy.gateway").warning("the update check failed", exc_info=True)
            await asyncio.sleep(update_every)

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        tasks = [asyncio.create_task(pass_loop())] if sweep_every > 0 else []
        tasks += [asyncio.create_task(update_loop())] if update_every > 0 else []
        yield
        for task in tasks:
            task.cancel()

    app = FastAPI(title="debussy gateway", lifespan=lifespan)

    @app.middleware("http")
    async def door(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        if director.opens(request, key):
            return await call_next(request)
        return director.refused("UNAUTHENTICATED", director.UNAUTHENTICATED)

    @app.exception_handler(DomainError)
    async def refusal(_: Request, e: DomainError) -> JSONResponse:
        return JSONResponse({"detail": str(e), "code": e.code}, status_code=STATUS[e.kind])

    @app.get("/health")
    def health() -> dict[str, bool]:
        return {"ok": True}

    app.include_router(director.router(key))
    for router in ROUTERS:
        app.include_router(router(bricks))
    return app


def main() -> None:  # `python -m debussy_gateway.app`
    import uvicorn

    key = Settings.from_env().director_key()
    uvicorn.run(create_app(key=key), host="127.0.0.1", port=int(os.environ.get("DEBUSSY_GATEWAY_PORT", "3151")))


if __name__ == "__main__":
    main()
