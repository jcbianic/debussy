"""GET /api/stream : SSE, le même format que src/gateway/http.ts de Debussy.
`event: snapshot` + `data: <Snapshot JSON>` à la connexion puis à chaque changement de contenu (`rev`),
`: keep-alive` toutes les 15 s (la console s'en sert pour savoir la connexion vivante)."""
from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator

from starlette.concurrency import run_in_threadpool

from . import journal
from .state import Source

KEEP_ALIVE_S = 15.0
POLL_S = 1.0   # le snapshot lui-même n'est recalculé qu'au plus tous les `Source.ttl` s


CLIENTS = 0   # flux SSE ouverts maintenant (/api/health)


async def events(source: Source, keep_alive: float = KEEP_ALIVE_S, poll: float = POLL_S) -> AsyncIterator[str]:
    global CLIENTS
    CLIENTS += 1
    opened = time.monotonic()
    journal.emit("sse-open", clients=CLIENTS)
    try:
        async for chunk in _events(source, keep_alive, poll):
            yield chunk
    finally:   # un client qui part, ou la passerelle qui s'arrête : le flux est annulé
        CLIENTS -= 1
        journal.emit("sse-close", clients=CLIENTS, open_s=round(time.monotonic() - opened))


async def _events(source: Source, keep_alive: float, poll: float) -> AsyncIterator[str]:
    last_rev, last_sent = None, time.monotonic()
    while True:
        snap = await run_in_threadpool(source.current)
        if snap.rev != last_rev:
            last_rev, last_sent = snap.rev, time.monotonic()
            yield f"event: snapshot\ndata: {snap.model_dump_json(exclude_none=True)}\n\n"
        elif time.monotonic() - last_sent >= keep_alive:
            last_sent = time.monotonic()
            yield ": keep-alive\n\n"
        await asyncio.sleep(poll)
