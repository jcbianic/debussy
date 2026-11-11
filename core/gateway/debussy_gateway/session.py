"""session: the Session brick over HTTP. Each route parses, calls `Sessions`, returns its view; the director is the caller.

GET  /sessions?status=&owner=&role=&thread=&q=&all=&roots=&sort=&asc=&limit=&offset=
                                                   a page of sessions (status: one, or ongoing | ended; q: a search; all: archived ones too;
                                                   roots: the roots of their trees, the ones no session owns; sort: started | cost | status |
                                                   name, descending unless asc; limit: 50, at most 200), the total, the capacity, the state
                                                   of all the sessions
POST /sessions                                     {name?, text, start?: {cwd, model, effort, role, title, thread, owner}}  create (201)
GET  /sessions/ceilings                            the cap on the runs at once on this machine, where it comes from, the budget, their bounds
PUT  /sessions/ceilings                            {cap?, reset_cap?, budget_usd?, period?, no_budget?}  set the cap or the budget (the next decision reads it), or hand them back
GET  /sessions/{key}?steps=N                       one session: its runs, its messages (the ledger alone: cheap, the console polls it);
                                                   with N, also the last N steps of its latest run, read from its stream
GET  /sessions/{key}/trace                         what its runs did: words, tools, files changed, skills, connectors, context, folder
GET  /sessions/{key}/tree                          its family: the root, every sub-session below, who said what to whom, its links
POST /sessions/{key}/annotate                      {title}  change its title, only that (empty clears it)
POST /sessions/{key}/messages                      {text, files?: [{name, data (base64)}]}  tell an existing session (archived or not: it
                                                   wakes); files alone make a message
GET  /sessions/{key}/files/{name}                  a file attached to one of its messages, shown inline
POST /sessions/{key}/stop                          {reason?}  interrupt its run; the session stays
POST /sessions/{key}/archive                       {reason?}  out of the default lists, its name free"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse
from pydantic import Base64Bytes, BaseModel

from debussy.build import Debussy
from debussy.kernel.caller import DIRECTOR
from debussy.session import (
    Archived,
    Attachment,
    Ceilings,
    Detail,
    Listing,
    SessionView,
    SetCeilings,
    Start,
    Stopped,
    Tell,
    Told,
    Trace,
    Tree,
)


class Upload(BaseModel):
    name: str
    data: Base64Bytes

    def attachment(self) -> Attachment:
        return Attachment(name=self.name, data=self.data)


class Say(BaseModel):
    text: str = ""
    files: list[Upload] = []


class Annotate(BaseModel):
    title: str = ""  # empty clears it


class Why(BaseModel):
    reason: str = ""


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(prefix="/sessions", tags=["sessions"])

    @r.get("", response_model=Listing)
    def list_sessions(
        status: str = "",
        owner: str = "",
        role: str = "",
        thread: str = "",
        q: str = "",
        all: bool = Query(False),
        roots: bool = Query(False),
        sort: str = "started",
        asc: bool = Query(False),
        limit: int = Query(50, ge=0, le=200),
        offset: int = Query(0, ge=0),
    ) -> Listing:
        return bricks().sessions.list(
            status=status,
            owner=owner,
            role=role,
            thread=thread,
            archived=None if all else False,
            query=q,
            roots=roots,
            sort=sort,
            asc=asc,
            limit=limit,
            offset=offset,
        )

    @r.post("", response_model=Told, status_code=201)
    def create_session(body: Tell) -> Told:
        return bricks().sessions.tell(body.model_copy(update={"start": body.start or Start()}), DIRECTOR)

    @r.get("/ceilings", response_model=Ceilings)  # before `/{key}`, which would take it for a session
    def session_ceilings() -> Ceilings:
        return bricks().sessions.ceilings()

    @r.put("/ceilings", response_model=Ceilings)
    def set_session_ceilings(body: SetCeilings) -> Ceilings:
        return bricks().sessions.set_ceilings(body, DIRECTOR)

    @r.get("/{key}", response_model=Detail)
    def get_session(key: str, steps: int = Query(0, ge=0)) -> Detail:
        return bricks().sessions.get(key, steps=steps)

    @r.get("/{key}/trace", response_model=Trace)
    def trace_of_session(key: str) -> Trace:
        return bricks().sessions.trace(key)

    @r.get("/{key}/tree", response_model=Tree)
    def tree_of_session(key: str) -> Tree:
        return bricks().sessions.tree(key)

    @r.post("/{key}/annotate", response_model=SessionView)
    def annotate_session(key: str, body: Annotate) -> SessionView:
        return bricks().sessions.annotate(key, body.title, DIRECTOR)

    @r.post("/{key}/messages", response_model=Told)
    def tell_session(key: str, body: Say) -> Told:
        return bricks().sessions.tell(Tell(name=key, text=body.text, files=[f.attachment() for f in body.files]), DIRECTOR)

    @r.get("/{key}/files/{name}", response_class=FileResponse)
    def session_file(key: str, name: str) -> FileResponse:
        return FileResponse(bricks().sessions.attachment(key, name), content_disposition_type="inline")

    @r.post("/{key}/stop", response_model=Stopped)
    def stop_session(key: str, body: Why | None = None) -> Stopped:
        return bricks().sessions.stop(key, DIRECTOR, body.reason if body else "")

    @r.post("/{key}/archive", response_model=Archived)
    def archive_session(key: str, body: Why | None = None) -> Archived:
        return bricks().sessions.archive(key, DIRECTOR, body.reason if body else "")

    return r
