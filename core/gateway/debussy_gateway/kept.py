"""kept: an answer is given again while nothing it says has moved (ADR 0126). A page reloaded, come back to, open twice or read by two
Directors asks what was read a moment ago: the ledger's mark (ADR 0087), read afresh for the price of a pragma, says whether it would be
read the same.

    KEPT          the GETs whose answers are kept, by path: what the console asks again and again of the ledger, or of the files the mark
                  stamps, and nothing else. The suite holds the list (`core/tests/test_polled.py`): a read of what the mark says nothing of
                  never enters it, and a read the console polls enters it or says why not
    LIVE          the parameter that has a route of `KEPT` also read what the mark says nothing of: asked with it, it answers anew
    RENDER        the header by which the console's server says that it draws a page: it waits for no reading of what was answered a moment
                  ago. It is given the last answer, though the ledger moved since, and no mark with it: the page, drawn at once, reads again
                  what it was given so as soon as it lives (`plugins/changes.client.ts`). Never one from before a Director's act (`acted`)
    FRESH         the routes whose page fixes something on the first answer (`useRead`'s `fresh`): a page is drawn on no former one of theirs
    Kept          the answers given at the mark all stands at: let go as soon as it moves, and `AGE` seconds after they were read, for what
                  the clock alone says of them (a delay that is over, a window of days)
    keeping(…)    the handler of a route `KEPT`, its answer kept: apart for each caller when the route takes its caller (`Who`)

Whoever asks what is being read waits for that reading, and one that fails is kept for no one. Until the watch has read the mark
(`changes.Watch`), nothing is kept: so it is in every test that runs no watch."""

from __future__ import annotations

import asyncio
import inspect
import time
from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import Request, Response

from debussy.kernel.caller import key

AGE = 25.0  # s: under the 30 s after which a page at rest reads again (ADR 0087, D3), or that read would be given the answer it comes to replace
MOST = 64  # answers at once, some 10 MB of the largest ones: a page asks a dozen; past it, the one read first goes
KEPT = frozenset(
    {
        "/account/providers",
        "/account/quota",
        "/account/quota/history",
        "/agents/{id}/assignments",
        "/assignments",
        "/boards",
        "/boards/{id}/lots/{lot}/conversations",
        "/boards/{id}/recruits",
        "/boards/{id}/routines",
        "/boards/{id}/steward",
        "/boards/{id}/stewards",
        "/cards",
        "/cards/awaiting",
        "/cards/board/{board}",
        "/cards/board/{board}/delivered",
        "/cards/board/{board}/stats",
        "/cards/board/{board}/waiting",
        "/cards/counts",
        "/cards/of-boards",
        "/cards/stats",
        "/cards/{id}",
        "/cards/{id}/relations",
        "/cards/{id}/timeline",
        "/host/history",
        "/instance/conversations",
        "/instance/draft",
        "/limits",
        "/plan",
        "/plan/recruits",
        "/queue/ceilings",
        "/sessions",
        "/sessions/ceilings",
        "/sessions/{key}",
        "/sessions/{key}/tree",
    }
)
LIVE = {"/sessions/{key}": "steps"}  # the last steps of its run, read from its stream
FRESH = frozenset({"/agents/{id}/assignments", "/assignments", "/cards/{id}"})
RENDER = "X-Debussy-Render"

Read = Callable[[Request], Coroutine[Any, Any, Response]]
Asked = tuple[str, str, bytes]  # who asks ("": whoever does), the path and the query


class Kept:
    """The answers given at the mark all stands at (`stands`: read afresh, "" while it cannot be told)."""

    def __init__(self, stands: Callable[[], str]) -> None:
        self._stands, self._at = stands, ""
        self._answers: dict[Asked, tuple[float, asyncio.Future[Response | None]]] = {}
        self._last: dict[Asked, tuple[float, Response]] = {}  # whatever the mark was, since a Director last acted

    def acted(self) -> None:
        """A Director moved the ledger: what was read before is given again to no one, a reading under way included."""
        self._last = {}

    async def answer(self, request: Request, who: str, read: Read, *, drawn: bool = False) -> Response:
        """What `read` answered `request` at this mark, else what it answers now. The mark is taken before the reading: a write meanwhile
        leaves an answer newer than its mark, which the next request lets go, never an older one. `drawn`: for a page the console's server
        draws (`RENDER`), what it last answered will do: `request.state.past` then says that it is of no mark."""
        at, now = self._stands(), time.monotonic()
        if not at:
            return await read(request)
        if at != self._at:
            self._at, self._answers = at, {}
        answers, asked = self._answers, (who, request.url.path, request.scope["query_string"])
        since, reading = answers.get(asked) or (now, None)
        if now - since >= AGE:
            reading = None
        if drawn and not (reading and reading.done()) and (last := self._last.get(asked)) is not None and now - last[0] < AGE:
            request.state.past = True
            return last[1]
        if reading is not None and (kept := await asyncio.shield(reading)) is not None:
            return kept
        return await self._read(request, read, answers, asked, now)

    async def _read(self, request: Request, read: Read, answers: dict[Asked, Any], asked: Asked, now: float) -> Response:
        reading: asyncio.Future[Response | None] = asyncio.get_running_loop().create_future()
        last, answer = self._last, None  # those of now: an act meanwhile makes others
        _put(answers, asked, (now, reading))
        try:
            answer = await read(request)
            _put(last, asked, (now, answer))
            return answer
        finally:
            reading.set_result(answer)  # none: it failed, and whoever waits for it reads by themselves
            if answer is None and answers.get(asked) == (now, reading):
                del answers[asked]


def _put(answers: dict[Asked, Any], asked: Asked, answer: object) -> None:
    """Puts it as the newest, and lets the oldest go beyond `MOST`."""
    answers.pop(asked, None)
    answers[asked] = answer
    if len(answers) > MOST:
        del answers[next(iter(answers))]


def keeping(path: str, endpoint: Callable[..., object], read: Read) -> Read:
    asks, live = "who" in inspect.signature(endpoint).parameters, LIVE.get(path, "")

    async def answered(request: Request) -> Response:
        kept: Kept | None = getattr(request.app.state, "kept", None)
        if kept is None or (live and request.query_params.get(live, "0") != "0"):
            return await read(request)
        drawn = RENDER in request.headers and path not in FRESH
        return await kept.answer(request, key(request.state.caller) if asks else "", read, drawn=drawn)

    return answered
