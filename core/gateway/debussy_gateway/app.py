"""app: the gateway, assembled. It knows the bricks only by their routers; it holds no rule.

    GET  /health
    /director       the Director's door: does a request present a badge; opened by a login or, while none exists, the key (director.py, ADR 0027, 0107)
    /instance…      which Debussy runs, for which instance, the newer versions published, its session and its restart (instance.py, ADR 0015)
    /sessions/…     the Session brick (session.py)
    /assignments/…       the Agent brick: a role held for an owner, played by sessions (agent.py)
    /boards/…       the Board brick (board.py)
    /cards/…        the Card brick (card.py)
    /plan…          the Plan brick: the plan read at a cut, an idea typed in, a decision taken (plan.py)
    /host…          the Host brick: the machine now, and its history (host.py)
    /queue…         the Queue brick: the line of long commands (queue.py)
    GET  /limits    the most a person may type where the console asks it, each brick's and each extension's (limits.py)
    POST /cli       the CLI of a run's work, run for the session its run token proves; a run's token alone opens it (cli.py, card 221)
    /runners…       the door of the runners: their join, their orders, their streams and the files they fetch (runners.py, ADR 0106)
    GET  /changes   a stream that tells the console the ledger changed, so that it reads again what it shows (changes.py, ADR 0087)
    …               the routes of the extensions that are loaded (extension.py, ADR 0057)
    /account…       the Claude Code account the sessions run under: its login, its logout (account.py)

A GET of the ledger takes its turn in the readers' lane, the others read beside it, and a few that cost less than their hop on the loop
(`AT_ONCE`; lanes.py, ADR 0095 D4); what the console asks again and again is given again while the ledger stands (kept.py, ADR 0126).

The director is the caller of every route, and whoever presents a Director's badge alone reaches one: to anyone else, every
route but /health and /director answers 401 (`director.opens`). A refusal (`kernel.errors.DomainError`) becomes HTTP in one place,
`STATUS`: not found 404, invalid 422, refused 409, as `{"detail": why, "code": CODE}` (a `pydantic.ValidationError` a brick lets out
is a 422 too, code INVALID). A background pass (`Debussy.sweep`, every `sweep_every` seconds: `DEBUSSY_GATEWAY_PASS`, 2 by default,
0.5 in the e2e, most of whose waits are for one) settles runs and delivers what waits,
so the console needs no other tick; a third reads where the ledger stands every `watch_every` seconds, which `/changes` tells
the console, and beside it a fourth reads again what the last pages were drawn on before it is too old (`Kept.refresh`). Another checks
Debussy's published versions at start and then every `update_every` seconds (6 h), so the console knows at once when the instance lags
(`GET /instance/update`); another reads the instance's folder against the branch it follows, fetching after `repository_delay` seconds
(60) and then every `repository_every` seconds (10 min, `GET /instance/repository`).

`main` serves it (`serve`, the door's too) on `Server`, uvicorn's with a main loop that sleeps a second at a time: at rest the
gateway wakes only for its tasks."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import time
import warnings
from collections.abc import AsyncIterator, Callable
from types import FrameType
from typing import Any, cast

import pydantic
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.routing import iter_route_contexts
from pydantic.warnings import UnsupportedFieldAttributeWarning
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from debussy import timing
from debussy.build import Debussy, build
from debussy.kernel.director import Directors
from debussy.kernel.errors import DomainError, Kind
from debussy.kernel.instance import debussy_build
from debussy.kernel.settings import Settings
from debussy_gateway import (
    account,
    agent,
    board,
    card,
    changes,
    cli,
    director,
    extension,
    host,
    instance,
    journal,
    kept,
    lanes,
    limits,
    plan,
    queue,
    runners,
    session,
)

STATUS = {Kind.NOT_FOUND: 404, Kind.INVALID: 422, Kind.REFUSED: 409}
ROUTERS = (
    instance.router,
    session.router,
    agent.router,
    board.router,
    board.library_router,
    instance.palettes_router,
    instance.styles_router,
    card.router,
    card.learning_router,
    plan.router,
    journal.router,
    host.router,
    queue.router,
    account.router,
)  # one per brick, the instance's and the account's: a function of `() -> Debussy` that returns an APIRouter


def lazily(debussy: Debussy | None) -> Callable[[], Debussy]:
    """The bricks an app serves: `debussy`, else those `build` opens on first use, so that importing an app opens no file."""
    holder: dict[str, Debussy] = {}

    def bricks() -> Debussy:
        if "d" not in holder:
            holder["d"] = debussy or build()
        return holder["d"]

    return bricks


def translate(app: FastAPI) -> None:
    """What every app of the gateway answers to a refusal: a `DomainError` by its kind's status, a request a brick built itself and
    pydantic refused as INVALID (422)."""

    @app.exception_handler(DomainError)
    async def refusal(_: Request, e: DomainError) -> JSONResponse:
        return JSONResponse({"detail": str(e), "code": e.code}, status_code=STATUS[e.kind])

    @app.exception_handler(pydantic.ValidationError)
    async def malformed(_: Request, e: pydantic.ValidationError) -> JSONResponse:
        why = "; ".join(f"{'.'.join(map(str, x['loc'])) or 'request'}: {x['msg']}" for x in e.errors())
        return JSONResponse({"detail": why, "code": "INVALID"}, status_code=STATUS[Kind.INVALID])


class Door:
    """The Director's door before every route (`director.opens`), a pure ASGI middleware: no task nor stream of its own per request."""

    def __init__(self, app: ASGIApp, directors: Directors | None) -> None:
        self.app, self.directors = app, directors

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or director.opens(Request(scope), self.directors):
            await self.app(scope, receive, send)
        else:
            await director.refused("UNAUTHENTICATED", director.UNAUTHENTICATED)(scope, receive, send)


class Timed:
    """Says in `Server-Timing` what the request took of the ledger's lock (ms), has a GET read apart (ADR 0095), and records it (timing,
    card 162), a pure ASGI middleware. Both are taken when the answer starts, as a stream's body is not the route's time. A GET's answer
    also says where the ledger stood before it was read (`changes.MARK`, the mark `/changes` sends), so that the console's
    first mark wakes no read when the ledger has not moved since its server's render (ADR 0087), and a write's where it left it; only to a
    caller the door knew (`director.opens`), as `/changes` is behind it: neither its refusal nor an open route answered without a badge
    says it. An answer of before says that it is one (`kept.PAST`). A write of theirs that moved it, or made on the instance, lets the
    answers of before go. `/changes`, a stream, is left alone."""

    def __init__(
        self, app: ASGIApp, bricks: Callable[[], Debussy], record: Callable[..., None], watch: changes.Watch, answers: kept.Kept
    ) -> None:
        self.app, self.bricks, self._record, self.watch, self.answers = app, bricks, record, watch, answers  # the relevé's `record`

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] == "/changes":
            await self.app(scope, receive, send)
            return
        began, recorded = time.perf_counter(), False
        # Taken before the route reads: a move while it reads leaves the mark older than what it read, never newer (a read again, not one missed).
        # Read afresh for a write: what others moved since the watch's last turn is none of its doing.
        reads = scope["method"] == "GET"
        stood = self.watch.now if reads else self.watch.left()

        def record(error: bool) -> float:
            nonlocal recorded
            elapsed, recorded = time.perf_counter() - began, True
            route = scope.get("route")
            name = f"{scope['method']} {route.path}" if route else "(none)"
            self._record("route", name, elapsed, took, error=error, slow=scope["path"] if route else None)
            return elapsed

        async def timed(message: Message) -> None:
            if message["type"] == "http.response.start":
                elapsed = record(message["status"] >= 500)
                headers = MutableHeaders(scope=message)
                headers.append(
                    "Server-Timing",
                    f"lock-wait;dur={took.waited * 1000:.1f}, lock-hold;dur={took.held * 1000:.1f}, total;dur={elapsed * 1000:.1f}",
                )
                mark = stood if reads else self.watch.left() if message["status"] < 300 else ""
                state = scope.get("state", {})
                if state.get("past"):
                    headers.append(kept.PAST, "1")
                if mark and state.get("known"):  # none until the watch first read the ledger
                    headers.append(changes.MARK, mark)
                    if not reads and (mark != stood or scope["path"].startswith("/instance/")):  # a pull moves what no mark tells
                        self.answers.acted()
            await send(message)

        with contextlib.ExitStack() as stack:
            took = stack.enter_context(self.bricks().metered())
            if reads:  # every GET reads on a connection of its own, waiting for no lock (ADR 0095)
                stack.enter_context(self.bricks().reading())
            try:
                await self.app(scope, receive, timed)
            finally:
                if not recorded:  # a route that raised before it answered is an error, counted before it goes on
                    record(True)


def create_app(
    debussy: Debussy | None = None,
    *,
    directors: Directors | None = None,
    sweep_every: float = 2.0,
    update_every: float = 6 * 3600,
    repository_every: float = 600.0,
    repository_delay: float = 60.0,
    watch_every: float = 1.0,
    timing_every: float = 60.0,
    found: extension.Found = extension.discover,
) -> FastAPI:
    """The gateway. `directors`: the Directors' key and logins, which it asks of whoever reaches it (`main` reads them in the
    runtime); None, it asks nothing, as for the tests that speak to it directly. `found`: where the extensions' gateway modules come from."""
    # A view builds on its first use (`kernel.views`), and so does FastAPI's adapter of a view taken as a request body: outside the
    # filter FastAPI puts around that build, for pydantic's warning that the body's alias means nothing to an adapter. The same filter.
    warnings.filterwarnings("ignore", "The 'alias' attribute", UnsupportedFieldAttributeWarning)
    edges = extension.Edges(found)
    bricks = lazily(debussy)

    watch = changes.Watch(lambda: bricks().mark())
    version, commit = debussy_build()
    recorder = timing.wire(lambda: bricks().settings.runtime / "timings", version=f"{version}@{commit}" if commit else version)

    async def pass_loop() -> None:
        while True:
            await asyncio.sleep(sweep_every)
            try:
                swept = await asyncio.to_thread(bricks().sweep)
                for n, t in cast(dict[str, timing.Took], swept["lock"]).items():
                    recorder.record("step", n, t.elapsed, t)
            except Exception:  # a pass that fails is logged, and the next one tries again
                logging.getLogger("debussy.gateway").exception("the engine's pass failed")

    async def update_loop() -> None:
        while True:
            try:
                await asyncio.to_thread(bricks().runtime.updates, True)
            except Exception:  # Debussy's repository unreachable: the last check stays, the next one tries again
                logging.getLogger("debussy.gateway").warning("the update check failed", exc_info=True)
            await asyncio.sleep(update_every)

    async def repository_loop() -> None:
        await asyncio.sleep(
            repository_delay
        )  # the pin's push, made by `debussy start`, may be running: the repository's lock does the rest
        while True:
            try:
                await asyncio.to_thread(bricks().instance.repository, True)
            except Exception:
                logging.getLogger("debussy.gateway").warning("the repository check failed", exc_info=True)
            await asyncio.sleep(repository_every)

    async def ready_loop() -> None:
        while True:
            await asyncio.sleep(kept.LOOK)
            try:
                await answers.refresh(app)
            except Exception:  # what failed is asked no more; the rest is, at the next look
                logging.getLogger("debussy.gateway").exception("what a page is drawn on could not be read again")

    def warm() -> None:
        """It asks git the commit that runs, once: `GET /instance` is on the loop."""
        with bricks().reading():
            bricks().instance.about()

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        lanes.bounded()
        await asyncio.to_thread(warm)
        tasks = [asyncio.create_task(pass_loop())] if sweep_every > 0 else []
        tasks += [asyncio.create_task(update_loop())] if update_every > 0 else []
        tasks += [asyncio.create_task(repository_loop())] if repository_every > 0 else []
        tasks += [asyncio.create_task(watch.run(watch_every)), asyncio.create_task(ready_loop())] if watch_every > 0 else []
        served = [
            r for r in iter_route_contexts(app.routes) if r.endpoint
        ]  # an included router is lazy: its routes are read through the context
        recorder.routes({f"{m} {r.path}": cast(Callable[..., object], r.endpoint) for r in served for m in r.methods or ()})
        tasks += [asyncio.create_task(recorder.run(timing_every))] if timing_every > 0 else []
        yield
        for task in tasks:
            task.cancel()
        await asyncio.to_thread(
            lambda: bricks().cards.servers.halt()
        )  # `debussy stop`, a restart and an update end the gateway here: no server outlives it (ADR 0097)
        recorder.flush()  # the minute under way is written now: the cancelled task is not awaited

    # no OpenAPI served (`/openapi.json`, `/docs`, `/redoc`): nothing reads it; the contract is `debussy_gateway.openapi`, for the console's types
    app = FastAPI(title="debussy gateway", lifespan=lifespan, openapi_url=None, docs_url=None, redoc_url=None)

    def stands() -> str:
        """The mark last read, and the ledger's read now: a write is seen at once whoever made it; an instance's file, written by a request
        too, by another hand at the watch's next turn."""
        return f"{watch.now}/{bricks().ledger_mark()}" if watch.now else ""

    app.state.kept = answers = kept.Kept(stands)

    app.add_middleware(Door, directors=directors)
    # added last, it is outermost: a refusal at the door is timed too
    app.add_middleware(Timed, bricks=bricks, record=recorder.record, watch=watch, answers=answers)
    translate(app)

    @app.get("/health")
    async def health() -> dict[str, bool]:
        return {"ok": True}

    routers = (
        director.router(directors, lambda: bricks().instance.definition),
        *(router(bricks) for router in ROUTERS),
        limits.router(bricks, edges),
        changes.router(watch),
        cli.router(bricks),
        runners.router(bricks, directors, watch),
    )
    # Into the app's own list: FastAPI draws a second time each route of a router it includes, and matches a request twice.
    for r in routers:
        app.routes.extend(r.routes)
    edges.mount(app, bricks)
    return app


class Server(uvicorn.Server):
    """uvicorn's server, whose main loop wakes once a second rather than ten times: uvicorn's sleeps 0.1 s between two looks at
    `should_exit`, so a gateway at rest would wake ten times a second for nothing. Each look still refreshes the `Date` header, once a
    second as before, and a signal to stop (`handle_exit`) wakes the loop at once."""

    def __init__(self, config: uvicorn.Config) -> None:
        super().__init__(config)
        self._asked = asyncio.Event()  # set by a stop asked
        self._loop: asyncio.AbstractEventLoop | None = None  # the loop that waits on it, once it runs

    async def main_loop(self) -> None:
        self._loop = asyncio.get_running_loop()
        while not await self.on_tick(0):  # 0: uvicorn refreshes its headers at a tick whose counter is a multiple of 10
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._asked.wait(), 1.0)

    def handle_exit(self, sig: int, frame: FrameType | None) -> None:
        super().handle_exit(sig, frame)
        if self._loop is not None:  # a signal runs in the main thread between two steps of the loop: it wakes it by its pipe
            self._loop.call_soon_threadsafe(self._asked.set)


def serve(app: FastAPI, **config: Any) -> None:
    """`app` served by `Server` until a signal stops it; `config`: uvicorn's. A Ctrl-C ends it quietly, as `uvicorn.run` does."""
    with contextlib.suppress(KeyboardInterrupt):
        Server(uvicorn.Config(app, **config)).run()


def main() -> None:  # `python -m debussy_gateway.app`
    directors = Settings.from_env().directors
    port = int(os.environ.get("DEBUSSY_GATEWAY_PORT", "3151"))
    made = create_app(directors=directors, sweep_every=float(os.environ.get("DEBUSSY_GATEWAY_PASS", "2")))
    # a console's `/changes` never ends by itself: a stop waits for it one second, not until `debussy stop` kills the gateway. No
    # access log: a line a request (a console's polling, about two a second per tab) in gateway.log, which nothing reads and nothing
    # bounds; the relevé counts the routes (`debussy timing top`)
    serve(made, host="127.0.0.1", port=port, timeout_graceful_shutdown=1, access_log=False)


if __name__ == "__main__":
    main()
