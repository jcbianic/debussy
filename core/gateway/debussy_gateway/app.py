"""app: the gateway, assembled. It knows the bricks only by their routers; it holds no rule.

    GET  /health
    /instance…      which Debussy runs, for which instance, and the newer versions published (instance.py, ADR 0015)
    /sessions/…     the Session brick (session.py)
    /boards/…       the Board brick (board.py)
    /cards/…        the Card brick (card.py)

The director is the caller of every route. A refusal (`kernel.errors.DomainError`) becomes HTTP in one place, `STATUS`:
not found 404, invalid 422, refused 409, with `detail` = "CODE: why". A background pass (`Debussy.sweep`, every `sweep_every`
seconds) settles runs and delivers what waits, so the console needs no other tick."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
from collections.abc import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from debussy.build import Debussy, build
from debussy.kernel.errors import DomainError, Kind
from debussy_gateway import board, card, instance, session

STATUS = {Kind.NOT_FOUND: 404, Kind.INVALID: 422, Kind.REFUSED: 409}
ROUTERS = (
    instance.router,
    session.router,
    board.router,
    card.router,
)  # one per brick, and the instance's: a function of `() -> Debussy` that returns an APIRouter


def create_app(debussy: Debussy | None = None, *, sweep_every: float = 2.0) -> FastAPI:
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

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        task = asyncio.create_task(pass_loop()) if sweep_every > 0 else None
        yield
        if task:
            task.cancel()

    app = FastAPI(title="debussy gateway", lifespan=lifespan)

    @app.exception_handler(DomainError)
    async def refusal(_: Request, e: DomainError) -> JSONResponse:
        return JSONResponse({"detail": str(e), "code": e.code}, status_code=STATUS[e.kind])

    @app.get("/health")
    def health() -> dict[str, bool]:
        return {"ok": True}

    for router in ROUTERS:
        app.include_router(router(bricks))
    return app


def main() -> None:  # `python -m debussy_gateway.app`
    import uvicorn

    uvicorn.run(create_app(), host="127.0.0.1", port=int(os.environ.get("DEBUSSY_GATEWAY_PORT", "3151")))


if __name__ == "__main__":
    main()
