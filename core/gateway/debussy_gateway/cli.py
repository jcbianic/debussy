"""cli: the CLI of a run's work, run by the gateway (card 221, ADR 0075 amended). The work knows a URL and a run token; the gateway runs
the real `debussy` for it, as the session the token proves.

    POST /cli   {argv, cwd, env, stdin}   `Authorization: Bearer <run token>`; `stdin` base64 or null
                200 application/x-ndjson, in the order they happen: {"out": b64} and {"err": b64} chunks of what the command wrote,
                then {"exit": n}, the command's own code. The bytes are base64's so that they arrive exact.
                401 NO_RUN: no token, a token that is unknown, or of a run that is over. The Director's session is no token: it
                opens every other route (`director.OPEN` lets this one through its door), and this one it never opens.

The command runs where the client was, with its environment, but for who asks: `DEBUSSY_SESSION_ID` and `DEBUSSY_RUN_ID` are the token's
(`Work.relayed`), never what the client declares. The ledger's lock is not held while it runs. A client that goes (the connection
drops) takes its command's process group with it: SIGTERM, then SIGKILL after `GRACE` seconds. The work's environment crosses here (the
launcher sends its own, which holds no `DEBUSSY_*` but its token and its job): the gateway hands on the instance's context, its port among it,
so that the runs the command starts reach the gateway again."""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import os
import signal
from collections.abc import AsyncGenerator, Callable

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

from debussy.build import Debussy
from debussy.kernel.caller import Bearer
from debussy.kernel.errors import invalid
from debussy.kernel.settings import Settings
from debussy.kernel.work import Work
from debussy_gateway import director

GRACE = 2.0  # seconds a command has to end on SIGTERM when its client is gone, before SIGKILL
CHUNK = 65536
NO_RUN = "ce jeton n'est pas celui d'un run vivant"
_reaping: set[asyncio.Task[None]] = set()  # the kills in progress: a task kept by no one may be collected before it ends


class Command(BaseModel):
    argv: list[str]
    cwd: str
    env: dict[str, str] = {}
    stdin: str | None = None  # base64


def work_of(settings: Settings) -> Work:
    return Work.of(settings)


def token_of(request: Request) -> str:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    return token.strip() if scheme.lower() == "bearer" else ""


def code_of(returncode: int) -> int:
    """The shell's code: a process a signal ended is 128 + the signal."""
    return returncode if returncode >= 0 else 128 - returncode


def line(**kv: str | int) -> bytes:
    return (json.dumps(kv) + "\n").encode()


async def reap(proc: asyncio.subprocess.Process) -> None:
    """SIGKILL the group of a process that did not end `GRACE` seconds after SIGTERM, and wait for it."""
    try:
        await asyncio.wait_for(proc.wait(), GRACE)
    except TimeoutError:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
        await proc.wait()


async def stream(proc: asyncio.subprocess.Process, stdin: bytes | None) -> AsyncGenerator[bytes]:
    """The command's output as it comes, then its exit; its group killed if the client is gone before."""
    chunks: asyncio.Queue[bytes | None] = asyncio.Queue()

    async def pump(reader: asyncio.StreamReader | None, key: str) -> None:
        while reader and (data := await reader.read(CHUNK)):
            await chunks.put(line(**{key: base64.b64encode(data).decode()}))
        await chunks.put(None)

    async def feed() -> None:
        if proc.stdin is None:
            return
        with contextlib.suppress(OSError):
            proc.stdin.write(stdin or b"")
            await proc.stdin.drain()
            proc.stdin.close()

    tasks = [asyncio.create_task(x) for x in (pump(proc.stdout, "out"), pump(proc.stderr, "err"), feed())]
    try:
        for _ in range(2):
            while (item := await chunks.get()) is not None:
                yield item
        yield line(exit=code_of(await proc.wait()))
    finally:
        for t in tasks:
            t.cancel()
        if proc.returncode is None:  # the client is gone: the group goes with it
            with contextlib.suppress(ProcessLookupError):
                os.killpg(proc.pid, signal.SIGTERM)
            task = asyncio.create_task(reap(proc))  # not awaited here: this generator is cancelled, and a wait would be too
            _reaping.add(task)
            task.add_done_callback(_reaping.discard)


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(tags=["cli"])

    @r.post("/cli", include_in_schema=False, response_model=None)  # a stream and no view: nothing for the console's types
    async def run(command: Command, request: Request) -> StreamingResponse | JSONResponse:
        d = bricks()
        bearer: Bearer | None = await asyncio.to_thread(lambda: d.sessions.bearer(token_of(request)))
        if bearer is None:
            return director.refused("NO_RUN", NO_RUN)
        work = work_of(d.settings)
        env = work.relayed(command.env, os.environ, bearer)
        try:
            stdin = base64.b64decode(command.stdin) if command.stdin is not None else None
            proc = await asyncio.create_subprocess_exec(
                work.debussy,
                *command.argv,
                cwd=command.cwd,
                env=env,
                stdin=asyncio.subprocess.PIPE if stdin is not None else asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                start_new_session=True,
            )
        except (OSError, ValueError) as e:
            raise invalid("CLI", f"la commande ne peut pas partir : {e}") from None
        return StreamingResponse(stream(proc, stdin), media_type="application/x-ndjson", headers={"Cache-Control": "no-cache"})

    return r
