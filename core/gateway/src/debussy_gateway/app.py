"""app: the gateway, assembled. It knows the bricks only by their routers; it holds no rule.

    GET  /health
    /sessions/…     the Session brick (session.py)

The director is the caller of every route. A refusal (`kernel.errors.DomainError`) becomes HTTP in one place, `STATUS`:
not found 404, invalid 422, refused 409, with `detail` = "CODE: why". A background pass (`Debussy.sweep`, every `sweep_every`
seconds) settles runs and delivers what waits, so the console needs no other tick."""
from __future__ import annotations

import asyncio
import contextlib
from typing import Callable, Optional

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from debussy.build import Debussy, build
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.settings import Settings
from debussy_gateway import session

STATUS = {Kind.NOT_FOUND: 404, Kind.INVALID: 422, Kind.REFUSED: 409}
ROUTERS = (session.router,)   # one per brick: a function of `() -> Debussy` that returns an APIRouter


def create_app(debussy: Optional[Debussy] = None, *, sweep_every: float = 2.0) -> FastAPI:
    holder: dict[str, Debussy] = {}

    def bricks() -> Debussy:   # built on first use, so importing the app opens no file
        if "d" not in holder:
            holder["d"] = debussy or build()
        return holder["d"]

    async def pass_loop():
        while True:
            await asyncio.sleep(sweep_every)
            with contextlib.suppress(Exception):
                await asyncio.to_thread(bricks().sweep)

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI):
        task = asyncio.create_task(pass_loop()) if sweep_every > 0 else None
        yield
        if task:
            task.cancel()

    app = FastAPI(title="debussy gateway", lifespan=lifespan)

    @app.exception_handler(DomainError)
    async def refusal(_: Request, e: DomainError):
        return JSONResponse({"detail": str(e), "code": e.code}, status_code=STATUS[e.kind])

    @app.get("/health")
    def health():
        return {"ok": True}

    for router in ROUTERS:
        app.include_router(router(bricks))
    return app


def main() -> None:   # `python -m debussy_gateway.app`
    import uvicorn
    uvicorn.run(create_app(), host="127.0.0.1", port=Settings.from_env().gateway_port)


if __name__ == "__main__":
    main()
