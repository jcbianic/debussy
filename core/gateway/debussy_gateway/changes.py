"""changes: the stream that tells the console the ledger changed (ADR 0087), so that it reads again what it shows when there is
something new rather than every 2 s.

    GET /changes    text/event-stream: an event `data: <mark>` as soon as the mark is known, then one each time it moves, and a
                    comment every `beat` seconds while it stays, which keeps the connection open through the console's relay

What changed is not said: the console reads again what it shows. `Watch` holds where the ledger and the instance's files the console's
shell reads stand (`Debussy.mark`, ADR 0087 amended), prefixed by this gateway's start, so that a restart is a change, read every `every`
seconds by one loop (`run`) for every console open on the gateway.
Every GET's answer says the mark the watch held when it came in (`MARK`, app.py's `Timed`): the console's server keeps the one of its
render, and the console's feed starts from it. A write's says the one it leaves (`Watch.left`): the tab that acted reads again behind its
act, not at the loop's next turn, and once."""

from __future__ import annotations

import asyncio
import logging
import secrets
from collections.abc import AsyncGenerator, Callable

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

RETRY_MS = 2000  # how long the browser waits before it opens the stream again, once it is lost
MARK = "X-Debussy-Mark"  # the header that says the mark a GET was read at, or the one a write leaves


class Watch:
    """Where the ledger and the instance's files the console's shell reads stand (`Debussy.mark`), and a wait for it to move."""

    def __init__(self, mark: Callable[[bool], str | None]):
        """`mark`: where the ledger and the instance's files stand (`Debussy.mark`), waiting for the ledger's lock or None at once while
        it is held."""
        self._mark = mark
        self._start = secrets.token_hex(4)
        self.now = ""
        self._missed = self._known = 0  # the writes gone by while the ledger's lock was held, and those of them `now` says
        self._moved = asyncio.Event()

    @property
    def behind(self) -> bool:
        """`now` may be older than a write already answered: it went by while the ledger's lock was held, and no reading began since."""
        return self._known < self._missed

    async def read(self) -> None:
        """Reads the mark and wakes whoever waits when it moved: in the loop, 100 to 250 microseconds, when the ledger's lock is free; in a
        thread, which waits for it, while it is held (the pass, a write) and at the first read, which opens the ledger."""
        missed, found = self._missed, self._mark(False) if self.now else None
        self._stands(found or await asyncio.to_thread(self._mark, True), missed)

    def left(self) -> str:
        """The mark a write leaves, said to every console at once; "" before the first reading, or while the ledger's lock is held (the
        answer waits for no pass): the loop says it then, and `behind` until it does."""
        if not self.now or (found := self._mark(False)) is None:
            self._missed += 1
            return ""
        self._stands(found, self._missed)
        return self.now

    def _stands(self, found: str | None, known: int) -> None:
        self._known = known
        if (mark := f"{self._start}:{found}") != self.now:
            self.now, moved, self._moved = mark, self._moved, asyncio.Event()
            moved.set()

    async def run(self, every: float) -> None:
        while True:
            try:
                await self.read()
            except Exception:
                logging.getLogger("debussy.gateway").exception("the mark could not be read")
            await asyncio.sleep(every)

    async def moved(self, timeout: float) -> bool:
        """Whether the mark moved within `timeout` seconds."""
        try:
            await asyncio.wait_for(self._moved.wait(), timeout)
        except TimeoutError:
            return False
        return True


async def stream(watch: Watch, beat: float) -> AsyncGenerator[str]:
    """The events of one console: the mark when it differs from the last one sent, else a comment every `beat` seconds."""
    yield f"retry: {RETRY_MS}\n\n"
    sent = ""
    while True:
        if watch.now and watch.now != sent:
            sent = watch.now
            yield f"data: {sent}\n\n"
        elif not await watch.moved(beat):
            yield ": still\n\n"


def router(watch: Watch, beat: float = 15.0) -> APIRouter:
    r = APIRouter()

    @r.get("/changes", include_in_schema=False)  # a stream, no view: nothing for the console's types
    async def changes() -> StreamingResponse:
        headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
        return StreamingResponse(stream(watch, beat), media_type="text/event-stream", headers=headers)

    return r
