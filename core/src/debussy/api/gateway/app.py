"""gateway: the session module over HTTP, for the console. The console holds no rule: it relays these routes.

    GET  /health
    GET  /sessions?status=&thread=&all=   the sessions (all: closed ones too) and the capacity
    POST /sessions                   {name?, text, cwd?, model?, effort?, thread?}  create a session and tell it (201)
    GET  /sessions/{key}?steps=N     one session
    POST /sessions/{key}/messages    {text}                      tell an existing session
    POST /sessions/{key}/stop        {reason?}

The director is the caller. Refusals map to HTTP: not found 404, bad options 422, refused by a gate 409.
A background pass (`Sessions.sweep`, every `sweep_every` seconds) settles runs, so the console needs no other tick."""
from __future__ import annotations

import asyncio
import contextlib
from typing import Callable, Optional

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from debussy.domain.session import Caller
from debussy.repository.settings import Settings
from debussy.service import build
from debussy.service.session_ops import Detail, Listing, Start, Stop, Stopped, Tell, Told
from debussy.service.sessions import SessionError, Sessions

DIRECTOR = Caller("director")
STATUS = {"NOT_FOUND": 404, "UNKNOWN": 404, "CLOSED": 409, "PAUSE": 409}


class NewSession(BaseModel):
    name: str = ""   # empty: the service names the session
    text: str = Field(min_length=1)
    cwd: str = ""
    model: str = ""
    effort: str = ""
    thread: str = ""


class Say(BaseModel):
    text: str = Field(min_length=1)


def create_app(sessions: Optional[Sessions] = None, *, sweep_every: float = 2.0) -> FastAPI:
    holder: dict[str, Sessions] = {}

    def svc() -> Sessions:
        if "s" not in holder:
            holder["s"] = sessions or build.sessions()
        return holder["s"]

    async def pass_loop():
        while True:
            await asyncio.sleep(sweep_every)
            with contextlib.suppress(Exception):
                await asyncio.to_thread(svc().sweep)

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI):
        task = asyncio.create_task(pass_loop()) if sweep_every > 0 else None
        yield
        if task:
            task.cancel()

    app = FastAPI(title="debussy gateway", lifespan=lifespan)

    def call(fn: Callable):
        try:
            return fn()
        except SessionError as e:
            raise HTTPException(STATUS.get(e.code, 422 if e.exit == 2 else 409 if e.exit == 3 else 404), f"{e.code}: {e.why}")

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/sessions", response_model=Listing)
    def list_sessions(status: str = "", thread: str = "", all: bool = Query(False)):
        return call(lambda: svc().list(status=status, thread=thread, closed=None if all else False))

    @app.post("/sessions", response_model=Told, status_code=201)
    def create_session(body: NewSession):
        return call(lambda: svc().tell(Tell(name=body.name, text=body.text, start=Start(cwd=body.cwd, model=body.model, effort=body.effort, thread=body.thread), fresh=True), DIRECTOR))

    @app.get("/sessions/{key}", response_model=Detail)
    def get_session(key: str, steps: int = 20):
        return call(lambda: svc().get(key, steps=steps))

    @app.post("/sessions/{key}/messages", response_model=Told)
    def tell_session(key: str, body: Say):
        return call(lambda: svc().tell(Tell(name=key, text=body.text), DIRECTOR))

    @app.post("/sessions/{key}/stop", response_model=Stopped)
    def stop_session(key: str, body: Stop = Stop()):
        return call(lambda: svc().stop(key, DIRECTOR, body.reason))

    return app


def main() -> None:   # `python -m debussy.api.gateway.app`
    import uvicorn
    uvicorn.run(create_app(), host="127.0.0.1", port=Settings.from_env().gateway_port)


if __name__ == "__main__":
    main()
