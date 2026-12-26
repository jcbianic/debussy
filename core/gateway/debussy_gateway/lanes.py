"""lanes: the turns the gateway's reads take (ADR 0095 D4, amended). A console page's server rendering asks some 27 reads at once; run on
as many threads, they handed the GIL to each other at every row SQLite stepped, and the burst cost six to thirteen times their sum (4 s of
CPU cold, for 0.3 s of work). So a GET that reads the ledger takes its turn in the **readers' lane**: one read at a time, and one that has
held the lane `LEASE` moves to the one slot beside it, so that a slow read holds the others up a lease at most and two reads run at once at
most. A read outside the ledger (`OUTSIDE`: it starts a process, reaches the network or reads a history of streams, and would hold the lane
while it waits), every other method and every async route keep anyio's default limiter, beside the lane: a write never waits for a read, and
the ledger's lock is untouched (ADR 0095 D2, D3). A read that costs less than its hop to a thread (`AT_ONCE`) is answered on the loop
itself: every page asks three of those, and each took 4 to 8 ms, its turn then the GIL, for 0.02 ms of work.

    Route        the class of every route of the gateway's routers: a sync endpoint made a coroutine that runs it in ONE hop of the
                 threadpool (FastAPI then checks and writes the answer on the loop, where it took a second hop), in its turn for a GET
                 of the ledger, which no answer given again takes (kept.py), and in no hop for one answered at once; drawn by FastAPI
                 when it is first read, not when the app is made
    OUTSIDE      the GETs read beside the lane, each with its why; the suite's guard and a measure alone add to it (below)
    AT_ONCE      the GETs answered on the loop, each with what it reads: a few small files, never a row of the ledger nor a process, which
                 would hold every other request; the suite holds it
    in_lane      the path of the GET that runs in the lane, in its thread ("" elsewhere): the suite's guard faults a process started or
                 a connection made under it
    bounded()    anyio's default limiter bounded to `THREADS`, for the event loop that serves

The limiters are the event loop's (an anyio `RunVar`, as anyio keeps its own default limiter): a test runs its apps on loops of its own."""

from __future__ import annotations

import asyncio
import functools
import inspect
import threading
from collections.abc import Callable, Collection, Coroutine
from contextvars import ContextVar
from typing import Any

import anyio
import anyio.to_thread
from anyio.lowlevel import RunVar
from fastapi import Request, Response
from fastapi.routing import APIRoute
from starlette.routing import Match, compile_path
from starlette.types import Scope

from debussy_gateway import kept

LEASE = 0.1  # s: a read that held the lane this long moves beside it; no read of a page's 27 takes it, a digest of 250 ms does
# The default limiter's threads: the reads OUTSIDE, the writes, the extensions' routes and FastAPI's own hops. Each thread keeps its
# reader of the ledger (ADR 0095 D1) and its malloc arena for good: anyio's 40 let bursts leave 22 to 42 behind (+60 to 85 MB). A page
# asks 5 reads outside at once; 8 leaves 3 for writes while they wait on their processes (with 4, six slow reads held a write 2 s).
THREADS = 8
# The GETs read beside the lane, by path: what each waits on besides the ledger. The suite faults a GET of the lane that starts a process or
# reaches the network (`core/conftest.py`, `unlaned`): an entry is born of that fault, or of a measure when it reads files by the thousand,
# and leaves when its GET no longer waits.
OUTSIDE = {
    "/account": "the harness's CLI asked who is logged in",
    "/account/found": "the harness's CLI asked who is logged in",
    "/avatars/{w}/upstream": "the image read in the library's copy, by the module Git",
    "/cards/board/{board}/clone": "the board's clones read by the module Git",
    "/cards/board/{board}/issues": "GitHub",
    "/cards/board/{board}/pull": "GitHub",
    "/cards/board/{board}/pulls": "GitHub",
    "/cards/board/{board}/releases": "the tags of the board's clones, by the module Git",
    "/cards/{id}/diff": "the card's branch read by the module Git, its pull request on GitHub",
    "/cards/{id}/links": "GitHub",
    "/cards/{id}/servers/{type}": "the card's worktree read by the module Git, its server started",
    "/instance/draft": "the instance's draft read by the module Git",
    "/instance/repository": "the instance's folder read against its branch, by the module Git",
    "/instance/update": "Debussy's repository, its published versions",
    "/instance/upkeep": "the instance's folder read by the module Git",
    "/library/boards/{word}/preview": "the board read in the library's copy, by the module Git",
    "/palettes": "each look read in the library's copy, by the module Git",
    "/palettes/{word}/preview": "the look read in the library's copy, by the module Git",
    "/personas/{word}/upstream": "the persona read in the library's copy, by the module Git",
    "/plan/issues": "GitHub",
    "/skills/sources/usage": "the stream of each run that ended since it was last asked: every run's, the first time",
    "/styles": "each look read in the library's copy, by the module Git",
    "/styles/{word}/preview": "the look read in the library's copy, by the module Git",
    "/templates/{word}/preview": "the template read in the library's copy, by the module Git",
}

# The GETs answered on the loop, by path, and what each reads. A measure alone adds to it.
AT_ONCE = {
    "/director": "the badge, as the door does, and the instance the bricks hold",
    "/director/logins": "the logins, and the version of each one's image, which is not read",
    "/director/persona": "the same",
    "/instance": "what runs, whose commit git said once, as the gateway started, and the instance the bricks hold",
    "/instance/artifacts": "the instance's `debussy.toml`",
    "/instance/extensions": "the instance the bricks hold",
    "/instance/shortcuts": "the instance the bricks hold",
}

in_lane: ContextVar[str] = ContextVar("in_lane", default="")


class _Lanes:
    def __init__(self) -> None:
        self.lane = anyio.CapacityLimiter(1)
        self.beside = anyio.CapacityLimiter(1)
        self.threads = anyio.CapacityLimiter(2)  # the lane's and the slot beside's: never the default limiter's, which a write needs


_DRAWING = threading.RLock()
_LANES: RunVar[_Lanes] = RunVar("the readers' lane")


def _lanes() -> _Lanes:
    if (lanes := _LANES.get(None)) is None:
        _LANES.set(lanes := _Lanes())
    return lanes


async def _in_turn(path: str, call: Callable[[], Any]) -> Any:
    """`call` in a thread, in its turn in the lane; held a lease, it moves beside when that slot is free, else it tries again a lease later."""
    lanes, token = _lanes(), object()
    await lanes.lane.acquire_on_behalf_of(token)
    held, loop = lanes.lane, asyncio.get_running_loop()
    timer: asyncio.TimerHandle

    def move() -> None:
        nonlocal held, timer
        try:
            lanes.beside.acquire_on_behalf_of_nowait(token)
        except anyio.WouldBlock:
            timer = loop.call_later(LEASE, move)
            return
        lanes.lane.release_on_behalf_of(token)
        held = lanes.beside

    timer = loop.call_later(LEASE, move)
    entered = in_lane.set(path)  # copied into the thread with the rest of the context
    try:
        return await anyio.to_thread.run_sync(call, limiter=lanes.threads)
    finally:
        in_lane.reset(entered)
        timer.cancel()
        held.release_on_behalf_of(token)


def _hop(sync: Callable[..., Any], lane: str) -> Callable[..., Any]:
    @functools.wraps(sync)  # FastAPI reads the parameters through it
    async def hop(*args: Any, **kwargs: Any) -> Any:
        call = functools.partial(sync, *args, **kwargs)
        return await (_in_turn(lane, call) if lane else anyio.to_thread.run_sync(call))

    return hop


def _at_once(sync: Callable[..., Any]) -> Callable[..., Any]:
    @functools.wraps(sync)
    async def here(**kwargs: Any) -> Any:  # as FastAPI calls it: by name
        return sync(**kwargs)

    return here


class Route(APIRoute):
    """A route of the gateway: its sync endpoint runs in one hop, in the readers' lane for a GET not `OUTSIDE`, or in none for a GET
    `AT_ONCE`, decided once, here. What FastAPI draws from its signature (a field for each parameter, one for the answer) waits for the
    first who reads it, a request or the contract (`openapi`): drawn with the app, some 270 routes cost it 0.2 s of CPU and 6 MB before its
    first answer."""

    def __init__(self, path: str, endpoint: Callable[..., Any], *, methods: Collection[str], **kwargs: Any) -> None:
        verbs = {m.upper() for m in methods}
        if not inspect.iscoroutinefunction(endpoint):
            reads = verbs == {"GET"}
            endpoint = _at_once(endpoint) if reads and path in AT_ONCE else _hop(endpoint, path if reads and path not in OUTSIDE else "")
        self.path, self.endpoint, self.methods = path, endpoint, verbs  # and the next line's: all that a request is matched on
        self.path_regex, self.path_format, self.param_convertors = compile_path(path)
        self._opening = path.partition("{")[0]
        self._undrawn: dict[str, Any] | None = kwargs

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        """An answer kept (`kept.KEPT`, `kept.AGO`) is given with no turn taken in the lane."""
        read = super().get_route_handler()
        return kept.keeping(self.path, self.endpoint, read) if self.path in kept.KEPT | kept.AGO and self.methods == {"GET"} else read

    def matches(self, scope: Scope) -> tuple[Match, Scope]:
        """A request asks each route of the gateway in turn: one whose path opens otherwise says no before it tries its pattern. (So a
        router of these is included under no prefix.)"""
        return super().matches(scope) if scope["path"].startswith(self._opening) else (Match.NONE, {})

    def __getattr__(self, name: str) -> Any:
        """Asked for what `__init__` left out: the route is drawn, once, whichever threads read it."""
        with _DRAWING:
            if (undrawn := vars(self).pop("_undrawn", None)) is not None:
                try:
                    super().__init__(self.path, self.endpoint, methods=self.methods, **undrawn)
                except Exception:  # a signature FastAPI refuses: the next who reads the route is told so too
                    self._undrawn = undrawn
                    raise
        return object.__getattribute__(self, name)


def bounded() -> None:
    """anyio's default limiter, of the running event loop, bounded to `THREADS`."""
    anyio.to_thread.current_default_thread_limiter().total_tokens = THREADS
