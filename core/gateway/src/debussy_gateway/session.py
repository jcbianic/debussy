"""session: the Session brick over HTTP. Each route parses, calls `Sessions`, returns its view; the director is the caller.

GET  /sessions?status=&thread=&all=   the sessions (all: closed ones too) and the capacity
POST /sessions                        {name?, text, cwd?, model?, effort?, thread?}  create a session and tell it (201)
GET  /sessions/{key}?steps=N          one session
GET  /sessions/{key}/tree             its family: the root, every sub-session below, who said what to whom
POST /sessions/{key}/messages         {text}  tell an existing session
POST /sessions/{key}/annotate         {title}  change its title (only the title)
POST /sessions/{key}/stop             {reason?}  kill its run; a reason also closes it"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from debussy.build import Debussy
from debussy.kernel.caller import DIRECTOR
from debussy.session import Detail, Listing, SessionView, Start, Stop, Stopped, Tell, Told, Tree


class NewSession(BaseModel):
    name: str = ""  # empty: the brick names the session
    text: str = Field(min_length=1)
    cwd: str = ""
    model: str = ""
    effort: str = ""
    thread: str = ""


class Annotate(BaseModel):
    title: str = ""  # empty clears it


class Say(BaseModel):
    text: str = Field(min_length=1)


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(prefix="/sessions", tags=["sessions"])

    @r.get("", response_model=Listing)
    def list_sessions(status: str = "", thread: str = "", all: bool = Query(False)):
        return bricks().sessions.list(status=status, thread=thread, closed=None if all else False)

    @r.post("", response_model=Told, status_code=201)
    def create_session(body: NewSession):
        start = Start(cwd=body.cwd, model=body.model, effort=body.effort, thread=body.thread)
        return bricks().sessions.tell(Tell(name=body.name, text=body.text, start=start, fresh=True), DIRECTOR)

    @r.get("/{key}", response_model=Detail)
    def get_session(key: str, steps: int = 20):
        return bricks().sessions.get(key, steps=steps)

    @r.get("/{key}/tree", response_model=Tree)
    def tree_of_session(key: str):
        return bricks().sessions.tree(key)

    @r.post("/{key}/messages", response_model=Told)
    def tell_session(key: str, body: Say):
        return bricks().sessions.tell(Tell(name=key, text=body.text), DIRECTOR)

    @r.post("/{key}/annotate", response_model=SessionView)
    def annotate_session(key: str, body: Annotate):
        return bricks().sessions.annotate(key, body.title, DIRECTOR)

    @r.post("/{key}/stop", response_model=Stopped)
    def stop_session(key: str, body: Stop = Stop()):
        return bricks().sessions.stop(key, DIRECTOR, body.reason)

    return r
