"""runners: the door of the runners (card 300, ADR 0106). A runner is a Director's machine; it speaks to the Hub by these routes alone.

    POST /runners/join   {login, password, name, protocol, id, token}   a machine joins: {id, token}. The Director's login and password open
                         it (a wrong one, 401 after a pause; the protocol number another than the Hub's, 409 with both numbers). `id` and
                         `token` presented from the folder of a runner renew it
    GET  /runners/{id}/orders?after=&wait=25   the runner's orders after the id `after`, waiting up to `wait` seconds (25 at most) for one
                         to be written: the answer is as soon as the ledger moves. Asking is a heartbeat
    POST /runners/{id}/orders/{n}/take         {former}: the order taken once, with the secret of the take, in clear this once
    POST /runners/{id}/orders/{n}/report       the order's end: {code, why, native, transcript}
    PUT  /runners/{id}/orders/{n}/stream?offset=   a piece of the order's stream, the body's bytes: the size kept (a push again is kept
                         once; a gap, 409 with the offset expected)
    GET  /runners/{id}/files/{key}   a file of the Hub by its key of place, only the media of this runner's sessions and the skills (a
                         folder goes as a tar); its ETag is the hash of its content, `If-None-Match` answers 304
    GET  /runners        the Director's: every runner, the Hub's too

Under `/runners/`, the Director's badge opens nothing: a runner's token (`Authorization: Bearer`) does, and only for its own id (401
`NO_RUNNER` otherwise). The ledger's lock is not held while the stream is written or a file is read."""

from __future__ import annotations

import asyncio
import hashlib
import io
import tarfile
import time
from collections.abc import Callable
from pathlib import Path

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from debussy.build import Debussy
from debussy.kernel.director import Directors
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.views import View
from debussy.runners import Joined, Order, Report, RunnerView, Taken
from debussy_gateway import cli, director
from debussy_gateway.changes import Watch
from debussy_gateway.lanes import Route

WAIT_MAX = 25.0  # seconds an orders request may wait for an order
NO_RUNNER = "ce jeton n'est pas celui de cet atelier"
MEDIA = "media/sessions"  # under the runtime: a session's files, by the id of the session
SKILLS = "skills"  # under the runtime


class Joining(BaseModel):
    login: str
    password: str
    name: str
    protocol: int
    id: str = ""
    token: str = ""


class Former(BaseModel):
    former: str = ""


class Kept(View):
    size: int


def served(runtime: Path, runner: str, sessions: Callable[[str], str], key: str) -> Path:
    """The file or folder of `key` this runner may fetch: `runtime:` and a relative path that climbs nowhere, under the skills or under
    the media of a session of this runner. Anything else is not found, a session of another runner's too."""
    root, _, rel = key.partition(":")
    parts = rel.split("/")
    if root != "runtime" or not rel or rel.startswith("/") or ".." in parts or "" in parts:
        raise invalid("PLACE", f"clé {key!r} : une racine connue et un chemin relatif sont attendus")
    skills = rel.startswith(f"{SKILLS}/")
    media = rel.startswith(f"{MEDIA}/") and len(parts) > 3 and sessions(parts[2]) == runner
    base = runtime / (SKILLS if skills else f"{MEDIA}/{parts[2]}" if media else "")
    path = (runtime / rel).resolve()
    if not (skills or media) or not path.is_relative_to(base.resolve()) or not path.exists():  # a link that leaves its base is not served
        raise not_found("FILE", f"fichier {key!r} inconnu")
    return path


def content(path: Path) -> tuple[bytes, str]:
    """A file's bytes and its ETag (the hash of its content); a folder as a tar of its files, its ETag the hash of their names and contents."""
    if path.is_file():
        data = path.read_bytes()
        return data, hashlib.sha256(data).hexdigest()
    seen, out = hashlib.sha256(), io.BytesIO()
    with tarfile.open(fileobj=out, mode="w") as tar:
        for f in sorted(x for x in path.rglob("*") if x.is_file() and x.resolve().is_relative_to(path.resolve())):
            name = f.relative_to(path).as_posix()
            data = f.read_bytes()
            seen.update(name.encode() + b"\0" + hashlib.sha256(data).digest())
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return out.getvalue(), seen.hexdigest()


def router(bricks: Callable[[], Debussy], directors: Directors | None, watch: Watch, *, listing: bool = True) -> APIRouter:
    """The routes of the door. `listing`: also `GET /runners`, the Director's, which the gateway serves and the door of the runners does not."""
    r = APIRouter(route_class=Route, tags=["runners"])
    tries = director.Tries(directors) if directors else None

    async def shut(request: Request, id: str) -> Response | None:
        """The door of a runner: None when the request holds the token of this runner, else the 401 to answer."""
        if await asyncio.to_thread(lambda: bricks().runners.proves(id, cli.token_of(request))):
            return None
        return director.refused("NO_RUNNER", NO_RUNNER)

    if listing:

        @r.get("/runners", response_model=list[RunnerView])
        def listed() -> list[RunnerView]:
            return bricks().runners.list()

    @r.post("/runners/join", response_model=Joined, responses={401: {}})
    async def join(body: Joining) -> Joined | Response:
        if directors is None or tries is None:
            raise refused("NO_DIRECTORS", "cette passerelle n'a pas de login de Directeur")
        async with tries.lock(body.login):
            try:
                badge = await tries.check(directors.opens, body.login, body.password)
            except DomainError as e:
                await asyncio.sleep(director.PAUSE)
                return director.refused(e.code, e.why)
            if badge is None:
                await asyncio.sleep(director.PAUSE)
                return director.refused("WRONG_LOGIN", director.WRONG_LOGIN)
        d = bricks()
        return await asyncio.to_thread(d.runners.join, body.login, body.name, protocol=body.protocol, id=body.id, token=body.token)

    @r.get("/runners/{id}/orders", response_model=list[Order], responses={401: {}})
    async def orders(request: Request, id: str, after: int = 0, wait: float = 0.0) -> list[Order] | Response:
        if (no := await shut(request, id)) is not None:
            return no
        end = time.monotonic() + min(max(wait, 0.0), WAIT_MAX)
        while True:
            mark = watch.now  # read before the orders: a write between the two moves the mark, and the wait below ends at once
            found = await asyncio.to_thread(lambda: bricks().runners.pending(id, after))
            left = end - time.monotonic()
            if found or left <= 0:
                return found
            if watch.now == mark:
                await watch.moved(left)

    @r.post("/runners/{id}/orders/{n}/take", response_model=Taken, responses={401: {}})
    async def take(request: Request, id: str, n: int, body: Former | None = None) -> Taken | Response:
        if (no := await shut(request, id)) is not None:
            return no
        return await asyncio.to_thread(bricks().runners.take, id, n, body.former if body else "")

    @r.post("/runners/{id}/orders/{n}/report", response_model=Order, responses={401: {}})
    async def report(request: Request, id: str, n: int) -> Order | Response:  # the body is read after the door: no token, 401 before 422
        if (no := await shut(request, id)) is not None:
            return no
        body = Report.model_validate_json(await request.body())
        return await asyncio.to_thread(bricks().runners.report, id, n, body)

    @r.put("/runners/{id}/orders/{n}/stream", response_model=Kept, responses={401: {}})
    async def push(request: Request, id: str, n: int, offset: int) -> Kept | Response:
        if (no := await shut(request, id)) is not None:
            return no
        data = await request.body()
        return Kept(size=await asyncio.to_thread(bricks().runners.push, id, n, offset, data))  # written with the lock released

    @r.get(
        "/runners/{id}/files/{key:path}", response_class=Response, responses={200: {"content": {"application/octet-stream": {}}}, 401: {}}
    )
    async def file(request: Request, id: str, key: str) -> Response:
        if (no := await shut(request, id)) is not None:
            return no
        d = bricks()

        def read() -> tuple[bytes, str]:
            path = served(d.settings.runtime, id, lambda sid: d.sessions.get(sid).session.runner, key)
            return content(path)

        data, etag = await asyncio.to_thread(read)
        if request.headers.get("if-none-match", "").strip('"') == etag:
            return Response(status_code=304, headers={"etag": f'"{etag}"'})
        return Response(data, media_type="application/octet-stream", headers={"etag": f'"{etag}"', "x-content-type-options": "nosniff"})

    return r
