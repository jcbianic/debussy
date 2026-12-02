"""door: the door of the runners as a service of its own (card 300, ADR 0106 D6). A second listen, in TLS, for the Directors' machines:
it serves `/runners/*` (not `GET /runners`, the Director's) and `/cli` (the work of a run at a runner), `/health`, and nothing else. It has no
Director's badge: a runner's token, a run token, or a Director's login at `join` opens each route, as on the gateway.

    create_door(debussy, directors=, watch_every=)   the app: the bricks are opened on first use, as the gateway's
    main()                                           `python -m debussy_gateway.door`: listens on DEBUSSY_RUNNERS_ADDRESS and
                                                     DEBUSSY_RUNNERS_PORT with the certificate `debussy start` made under the runtime

It runs beside the gateway, in a process of its own: the ledger is shared by its file, and a wait for an order ends when the ledger moves,
whoever moved it (`Ledger.mark`)."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
from collections.abc import AsyncIterator

from fastapi import FastAPI

from debussy.build import Debussy, build
from debussy.kernel.director import Directors
from debussy.kernel.settings import Settings
from debussy_gateway import changes, cli, runners
from debussy_gateway.app import translate


def create_door(debussy: Debussy | None = None, *, directors: Directors | None = None, watch_every: float = 1.0) -> FastAPI:
    """The door. `directors`: the logins `join` checks. `watch_every`: how often the ledger's mark is read, which ends a wait for an order."""
    holder: dict[str, Debussy] = {}

    def bricks() -> Debussy:  # built on first use, so importing the door opens no file
        if "d" not in holder:
            holder["d"] = debussy or build()
        return holder["d"]

    watch = changes.Watch(lambda: bricks().mark())

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        task = asyncio.create_task(watch.run(watch_every)) if watch_every > 0 else None
        yield
        if task:
            task.cancel()

    app = FastAPI(title="debussy door of the runners", lifespan=lifespan, openapi_url=None, docs_url=None, redoc_url=None)
    translate(app)

    @app.get("/health")
    def health() -> dict[str, bool]:
        return {"ok": True}

    app.include_router(runners.router(bricks, directors, watch, listing=False))
    app.include_router(cli.router(bricks))
    return app


def main() -> None:  # `python -m debussy_gateway.door`
    import uvicorn

    logging.basicConfig(level=logging.INFO)
    settings = Settings.from_env()
    tls = settings.runtime / "runners" / "tls"
    uvicorn.run(
        create_door(directors=settings.directors),
        host=os.environ["DEBUSSY_RUNNERS_ADDRESS"],
        port=int(os.environ["DEBUSSY_RUNNERS_PORT"]),
        ssl_certfile=str(tls / "cert.pem"),
        ssl_keyfile=str(tls / "key.pem"),
        timeout_graceful_shutdown=1,
    )


if __name__ == "__main__":
    main()
