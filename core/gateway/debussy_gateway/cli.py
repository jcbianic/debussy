"""cli: the CLI of a run's work, run by the gateway (card 221, ADR 0075 amended). The work knows a URL and a run token; the gateway runs
the real `debussy` for it, as the session the token proves.

    POST /cli   {argv, cwd, env, stdin, files}   `Authorization: Bearer <run token>`; `stdin` base64 or null; `files` (a run at a runner,
                ADR 0106 D12): the content, base64, of each word of the argv that names a regular file under the client's cwd, by its
                relative path. The command then runs in a folder of the Hub's, thrown away after it, where those files are at those paths:
                the client's cwd is a place of its machine, which the Hub has not. Bounded as the files of a message (`check_files`)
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
import shutil
import signal
import tempfile
from collections.abc import AsyncGenerator, Callable
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

from debussy.build import Debussy
from debussy.kernel.caller import Bearer
from debussy.kernel.errors import invalid
from debussy.kernel.settings import Settings
from debussy.kernel.work import Work
from debussy.session import check_files
from debussy_gateway import director

GRACE = 2.0  # seconds a command has to end on SIGTERM when its client is gone, before SIGKILL
CHUNK = 65536
AWAY = "cette commande lance du travail sur la machine du siège ; un run qui travaille ailleurs ne la demande pas"
MACHINE = ("run", "test")  # the nouns whose every verb runs work on the Hub's machine (the queue's), and `card artifact --run`
OUTSIDE = (
    "un run qui travaille ailleurs ne lit aucun fichier du siège : un fichier se donne par files, en chemin relatif qui ne remonte pas"
)
NO_RUN = "ce jeton n'est pas celui d'un run vivant"
_reaping: set[asyncio.Task[None]] = set()  # the kills in progress: a task kept by no one may be collected before it ends


class Command(BaseModel):
    argv: list[str]
    cwd: str
    env: dict[str, str] = {}
    stdin: str | None = None  # base64
    files: dict[str, str] | None = (
        None  # relative path -> base64: sent by a runner's launcher only (None: the Hub's, which runs where it was)
    )


def work_of(settings: Settings) -> Work:
    return Work.of(settings)


def token_of(request: Request) -> str:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    return token.strip() if scheme.lower() == "bearer" else ""


def code_of(returncode: int) -> int:
    """The shell's code: a process a signal ended is 128 + the signal."""
    return returncode if returncode >= 0 else 128 - returncode


def of_the_machine(argv: list[str]) -> bool:
    """Whether `argv` asks the Hub's machine to run something: `run`, `test`, or `card artifact --run`."""
    return bool(argv) and (argv[0] in MACHINE or (argv[:2] == ["card", "artifact"] and "--run" in argv))


def reaches_outside(argv: list[str]) -> bool:
    """Whether an argument of `argv` (or the value of an `--opt=value`) names a path outside the folder `files` unfolds: absolute, `~`, or climbing."""
    for arg in argv:
        for part in {arg, arg.partition("=")[2]} - {""}:
            if part.startswith(("/", "~")) or ".." in part.replace("\\", "/").split("/"):
                return True
    return False


async def refusal(why: str) -> AsyncGenerator[bytes]:
    """The stream of a command that is not run: its reason on stderr, then exit 3 (refused by the state or the caller's rights)."""
    yield line(err=base64.b64encode((why + "\n").encode()).decode())
    yield line(exit=3)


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


async def stream(proc: asyncio.subprocess.Process, stdin: bytes | None, folder: Path | None = None) -> AsyncGenerator[bytes]:
    """The command's output as it comes, then its exit; its group killed if the client is gone before; its `folder` removed at the end."""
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
        if folder:
            task = asyncio.create_task(asyncio.to_thread(shutil.rmtree, folder, True))
            _reaping.add(task)
            task.add_done_callback(_reaping.discard)
        if proc.returncode is None:  # the client is gone: the group goes with it
            with contextlib.suppress(ProcessLookupError):
                os.killpg(proc.pid, signal.SIGTERM)
            task = asyncio.create_task(reap(proc))  # not awaited here: this generator is cancelled, and a wait would be too
            _reaping.add(task)
            task.add_done_callback(_reaping.discard)


def unfolded(files: dict[str, str]) -> Path:
    """The `files` of a command written, at their relative paths, in a new folder; the folder. A path that is absolute or climbs is invalid."""
    folder = Path(tempfile.mkdtemp(prefix="debussy-cli-"))
    try:
        datas = {name: base64.b64decode(data, validate=True) for name, data in files.items()}
        check_files([len(d) for d in datas.values()])
        for name, data in datas.items():
            path = (folder / name).resolve()
            if name.startswith("/") or not path.is_relative_to(folder.resolve()) or path == folder.resolve():
                raise invalid("CLI", f"fichier {name!r} : un chemin relatif qui ne remonte nulle part est attendu")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    except ValueError:
        shutil.rmtree(folder, ignore_errors=True)
        raise invalid("CLI", "fichiers : du base64 est attendu") from None
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return folder


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(tags=["cli"])

    @r.post("/cli", include_in_schema=False, response_model=None)  # a stream and no view: nothing for the console's types
    async def run(command: Command, request: Request) -> StreamingResponse | JSONResponse:
        d = bricks()
        bearer: Bearer | None = await asyncio.to_thread(lambda: d.sessions.bearer(token_of(request)))
        if bearer is None:
            return director.refused("NO_RUN", NO_RUN)
        if bearer.away and of_the_machine(command.argv):
            return StreamingResponse(refusal(AWAY), media_type="application/x-ndjson")
        if bearer.away and (reaches_outside(command.argv) or command.files is None):
            return StreamingResponse(refusal(OUTSIDE), media_type="application/x-ndjson")
        work = work_of(d.settings)
        env = work.relayed(command.env, os.environ, bearer)
        folder = await asyncio.to_thread(unfolded, command.files) if command.files is not None else None
        try:
            stdin = base64.b64decode(command.stdin) if command.stdin is not None else None
            proc = await asyncio.create_subprocess_exec(
                work.debussy,
                *command.argv,
                cwd=folder or command.cwd,
                env=env,
                stdin=asyncio.subprocess.PIPE if stdin is not None else asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                start_new_session=True,
            )
        except (OSError, ValueError) as e:
            if folder:
                shutil.rmtree(folder, ignore_errors=True)
            raise invalid("CLI", f"la commande ne peut pas partir : {e}") from None
        return StreamingResponse(stream(proc, stdin, folder), media_type="application/x-ndjson", headers={"Cache-Control": "no-cache"})

    return r
