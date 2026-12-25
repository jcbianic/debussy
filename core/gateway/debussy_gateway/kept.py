"""kept: an answer is given again while nothing it says has moved (ADR 0126). A page reloaded, come back to, open twice or read by two
Directors asks what was read a moment ago: the ledger's mark (ADR 0087), read afresh for the price of a pragma, says whether it would be
read the same.

    KEPT          the GETs whose answers are kept, by path: what the console asks again and again of the ledger, or of the files the mark
                  stamps, and nothing else. The suite holds the list (`core/tests/test_polled.py`): a read of what the mark says nothing of
                  never enters it, and a read the console polls enters it or says why not
    LIVE          the parameter that has a route of `KEPT` also read what the mark says nothing of: asked with it, it answers anew
    RENDER        the header by which the console's server says that it draws a page: it waits for no reading of what was answered a moment
                  ago. It is given the last answer, though the ledger moved since, and told so (`PAST`): the page, drawn at once, reads again
                  what it was given so as soon as it lives (`plugins/changes.client.ts`). Never one from before a Director's act (`acted`)
    refresh(…)    what the last pages were drawn on, read again by the gateway itself before it is too old, where the ledger moved since: a
                  console opened after an hour waits no more than one read a moment ago, and is told no older. At rest it reads nothing
    FRESH         the routes whose page fixes something on the first answer (`useRead`'s `fresh`): a page is drawn on no former one of theirs
    AGO           the GETs of what no mark tells (the machine, git, a check kept in memory) that every page draws, in its header: a page is
                  drawn on their answer of less than `AGE` ago, whoever asked it, and reads it again as it lives; whoever else asks has it read
    ALSO          those of `AGO` that read the ledger too: whoever asks what is being read of them waits for that reading at its mark alone
    Kept          the answers given at the mark all stands at: let go as soon as it moves, and `AGE` seconds after they were read, for what
                  the clock alone says of them (a delay that is over, a window of days)
    keeping(…)    the handler of a route `KEPT` or `AGO`, its answer kept: apart for each caller when the route takes its caller (`Who`)

Whoever asks what is being read waits for that reading, and one that fails is kept for no one (of `AGO`, whoever waited fails with it). Until the watch has read the mark
(`changes.Watch`), nothing is kept: so it is in every test that runs no watch."""

from __future__ import annotations

import asyncio
import inspect
import time
from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import Request, Response
from starlette.types import ASGIApp, Message, Scope

from debussy.kernel.caller import key

AGE = 25.0  # s: under the 30 s after which a page at rest reads again (ADR 0087, D3), or that read would be given the answer it comes to replace
LOOK = 10.0  # s: between two `refresh`: what would be past its age at the next one is read again
READY = 32  # what it keeps ready, the last asked by a page's render: what stands around every page, the Home's and two boards' are 28, 0.2 s of reading every 20 s
MOST = 64  # answers at once, some 10 MB of the largest ones, 25 of a journal's pages: a page asks a dozen; past it, the one read first goes
KEPT = frozenset(
    {
        "/account/providers",
        "/account/quota",
        "/account/quota/history",
        "/agents/{id}/assignments",
        "/assignments",
        "/assignments/calls",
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
        "/instance/conversations/counts",
        "/instance/draft",
        "/instance/setup",
        "/journal",
        "/journal/digest",
        "/limits",
        "/plan",
        "/plan/counts",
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
AGO = frozenset({"/host", "/instance/repository", "/instance/update", "/instance/upkeep"})
ALSO = frozenset({"/instance/upkeep"})
RENDER = "X-Debussy-Render"
PAST = "X-Debussy-Past"  # the header that says so of an answer of a moment ago (`request.state.past`), its mark being where the ledger stands now

# What a server says of a request (ASGI), nothing of what the app adds to it on its way to the route.
CAME = ("type", "asgi", "http_version", "server", "client", "scheme", "method", "root_path", "path", "raw_path", "query_string", "headers")

Read = Callable[[Request], Coroutine[Any, Any, Response]]
Asked = tuple[str, str, bytes]  # who asks ("": whoever does), the path and the query


class Kept:
    """The answers given at the mark all stands at (`stands`: read afresh, "" while it cannot be told)."""

    def __init__(self, stands: Callable[[], str]) -> None:
        self._stands, self._at = stands, ""
        self._answers: dict[Asked, tuple[float, asyncio.Future[Response | None]]] = {}
        self._last: dict[Asked, tuple[float, str, Response]] = {}  # and its mark, whatever it was, since a Director last acted
        self._drawn: dict[Asked, Scope] = {}  # what the last pages drawn asked, as it came
        self._under: dict[tuple[Asked, str], tuple[float, asyncio.Future[Response]]] = {}  # `AGO`'s under way, `ALSO`'s by mark

    def acted(self) -> None:
        """A Director moved the ledger, pulled the instance or had it checked (`fresh`): what was read before is given again to no one, a
        reading under way included."""
        self._last, self._under = {}, {}

    async def answer(self, request: Request, who: str, read: Read, *, drawn: bool = False) -> Response:
        """What `read` answered `request` at this mark, else what it answers now. The mark is taken before the reading: a write meanwhile
        leaves an answer newer than its mark, which the next request lets go, never an older one. `drawn`: for a page the console's server
        draws (`RENDER`), what it last answered will do, of this mark or of less than `AGE`: `request.state.past` then says so."""
        at, now = self._stands(), time.monotonic()
        if not at:
            return await read(request)
        if at != self._at:
            self._at, self._answers = at, {}
        answers, asked = self._answers, (who, request.url.path, request.scope["query_string"])
        since, reading = answers.get(asked) or (now, None)
        if now - since >= AGE:
            reading = None
        if drawn:
            _put(self._drawn, asked, {k: request.scope[k] for k in CAME if k in request.scope}, READY)
            if not (reading and reading.done()) and (last := self._last.get(asked)) and (last[1] == at or now - last[0] < AGE):
                request.state.past = True
                return last[2]
        if reading is not None and (kept := await asyncio.shield(reading)) is not None:
            return kept
        return await self._read(request, read, answers, asked, (now, at))

    async def ago(self, request: Request, who: str, read: Read, *, drawn: bool) -> Response:
        """What `read` answers now of what no mark tells (`AGO`); for a page the console's server draws, what it answered less than `AGE` ago.
        One reading for all who ask meanwhile: a page asks twice (its server, then its browser), and GitHub, when it does not answer, holds a
        thread 30 s."""
        if not (at := self._stands()):
            return await read(request)
        last, under, now = self._last, self._under, time.monotonic()
        asked = (who, request.url.path, request.scope["query_string"])
        if drawn and asked in last and now - last[asked][0] < AGE:
            request.state.past = True
            return last[asked][2]
        what = asked, at if request.url.path in ALSO else ""
        if what not in under:
            under[what] = now, asyncio.ensure_future(read(request))
            under[what][1].add_done_callback(lambda _: under.pop(what))
        since, reading = under[what]
        answer = await asyncio.shield(reading)
        _put(last, asked, (since, "", answer), MOST)
        if asked[2]:  # « Vérifier » (`fresh`), the one query they take: what it says is newer than what the path said
            self.acted()
        return answer

    async def refresh(self, app: ASGIApp) -> None:
        """Asks `app` again, as a console would, what the last pages were drawn on and would be too old at the next look, where the ledger
        moved since: the door, the lane and the relevé see requests like any others. What is answered no more (a board gone, a badge that
        ended) is asked no more."""
        at = self._stands() if self._drawn else ""
        for asked, came in [*self._drawn.items()]:
            last = self._last.get(asked)
            if last and (last[1] == at or time.monotonic() - last[0] < AGE - LOOK):
                continue
            status = 0
            try:
                status = await _status(app, came)
            finally:
                if status != 200:
                    self._drawn.pop(asked, None)

    async def _read(self, request: Request, read: Read, answers: dict[Asked, Any], asked: Asked, asked_at: tuple[float, str]) -> Response:
        reading: asyncio.Future[Response | None] = asyncio.get_running_loop().create_future()
        last, answer = self._last, None  # those of now: an act meanwhile makes others
        now, at = asked_at
        _put(answers, asked, (now, reading), MOST)
        try:
            answer = await read(request)
            _put(last, asked, (now, at, answer), MOST)
            return answer
        finally:
            reading.set_result(answer)  # none: it failed, and whoever waits for it reads by themselves
            if answer is None and answers.get(asked) == (now, reading):
                del answers[asked]


def _put(kept: dict[Asked, Any], asked: Asked, what: object, most: int) -> None:
    """Puts it as the newest, and lets the oldest go beyond `most`."""
    kept.pop(asked, None)
    kept[asked] = what
    if len(kept) > most:
        del kept[next(iter(kept))]


async def _status(app: ASGIApp, came: Scope) -> int:
    """Asks `app` what a render asked of it, as a console would; the status of its answer."""
    status = 0

    async def no_body() -> Message:
        return {"type": "http.request"}

    async def heard(message: Message) -> None:
        nonlocal status
        status = message.get("status", status)

    await app({**came, "headers": [h for h in came["headers"] if h[0] != RENDER.lower().encode()]}, no_body, heard)
    return status


def keeping(path: str, endpoint: Callable[..., object], read: Read) -> Read:
    asks, live = "who" in inspect.signature(endpoint).parameters, LIVE.get(path, "")

    async def answered(request: Request) -> Response:
        kept: Kept | None = getattr(request.app.state, "kept", None)
        if kept is None or (live and request.query_params.get(live, "0") != "0"):
            return await read(request)
        drawn = RENDER in request.headers and path not in FRESH
        given = kept.ago if path in AGO else kept.answer
        return await given(request, key(request.state.caller) if asks else "", read, drawn=drawn)

    return answered
