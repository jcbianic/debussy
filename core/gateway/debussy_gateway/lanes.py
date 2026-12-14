"""lanes: the turns the gateway's reads take (ADR 0095 D4, amended). A console page's server rendering asks some 27 reads at once; run on
as many threads, they handed the GIL to each other at every row SQLite stepped, and the burst cost six to thirteen times their sum (4 s of
CPU cold, for 0.3 s of work). So a GET that reads the ledger takes its turn in the **readers' lane**: one read at a time, and one that has
held the lane `LEASE` moves to the one slot beside it, so that a slow read holds the others up a lease at most and two reads run at once at
most. A read outside the ledger (`OUTSIDE`: it starts a process or reaches the network, and would hold the lane while it waits), every other
method and every async route keep anyio's default limiter, beside the lane: a write never waits for a read, and the ledger's lock is
untouched (ADR 0095 D2, D3).

    Route        the class of every route of the gateway's routers: a sync endpoint made a coroutine that runs it in ONE hop of the
                 threadpool (FastAPI then checks and writes the answer on the loop, where it took a second hop), in its turn for a GET
                 of the ledger
    OUTSIDE      the GETs read beside the lane, each with its why: a list that only shrinks
    in_lane      the path of the GET that runs in the lane, in its thread ("" elsewhere): the suite's guard faults a process started or
                 a connection made under it
    bounded()    anyio's default limiter bounded to `THREADS`, for the event loop that serves

The limiters are the event loop's (an anyio `RunVar`, as anyio keeps its own default limiter): a test runs its apps on loops of its own."""

from __future__ import annotations

import asyncio
import functools
import inspect
from collections.abc import Callable
from contextvars import ContextVar
from typing import Any

import anyio
import anyio.to_thread
from anyio.lowlevel import RunVar
from fastapi.routing import APIRoute

LEASE = 0.1  # s: a read that held the lane this long moves beside it; no read of a page's 27 takes it, a digest of 250 ms does
# The default limiter's threads: the reads OUTSIDE, the writes, the extensions' routes and FastAPI's own hops. Each thread keeps its
# reader of the ledger (ADR 0095 D1) and its malloc arena for good: anyio's 40 let bursts leave 22 to 42 behind (+60 to 85 MB). A page
# asks 5 reads outside at once; 8 leaves 3 for writes while they wait on their processes (with 4, six slow reads held a write 2 s).
THREADS = 8
# The GETs read beside the lane, by path: what each waits on besides the ledger. The suite faults a GET of the lane that starts a process or
# reaches the network (`core/conftest.py`, `unlaned`): an entry is born of that fault, and leaves when its GET no longer waits.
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
    "/instance": "Debussy's own commit, by the module Git",
    "/instance/draft": "the instance's draft read by the module Git",
    "/instance/repository": "the instance's folder read against its branch, by the module Git",
    "/instance/update": "Debussy's repository, its published versions",
    "/instance/upkeep": "the instance's folder read by the module Git",
    "/library/boards/{word}/preview": "the board read in the library's copy, by the module Git",
    "/palettes": "each look read in the library's copy, by the module Git",
    "/palettes/{word}/preview": "the look read in the library's copy, by the module Git",
    "/personas/{word}/upstream": "the persona read in the library's copy, by the module Git",
    "/plan/issues": "GitHub",
    "/styles": "each look read in the library's copy, by the module Git",
    "/styles/{word}/preview": "the look read in the library's copy, by the module Git",
    "/templates/{word}/preview": "the template read in the library's copy, by the module Git",
}

in_lane: ContextVar[str] = ContextVar("in_lane", default="")


class _Lanes:
    def __init__(self) -> None:
        self.lane = anyio.CapacityLimiter(1)
        self.beside = anyio.CapacityLimiter(1)
        self.threads = anyio.CapacityLimiter(2)  # the lane's and the slot beside's: never the default limiter's, which a write needs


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


class Route(APIRoute):
    """A route of the gateway: its sync endpoint runs in one hop, in the readers' lane for a GET not `OUTSIDE`, decided once, here."""

    def __init__(self, path: str, endpoint: Callable[..., Any], **kwargs: Any) -> None:
        if not inspect.iscoroutinefunction(endpoint):
            read = set(kwargs.get("methods") or ()) == {"GET"} and path not in OUTSIDE
            endpoint = _hop(endpoint, path if read else "")
        super().__init__(path, endpoint, **kwargs)


def bounded() -> None:
    """anyio's default limiter, of the running event loop, bounded to `THREADS`."""
    anyio.to_thread.current_default_thread_limiter().total_tokens = THREADS
