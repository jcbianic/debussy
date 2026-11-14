"""agent: the Agent brick over HTTP. Each route calls `Assignments` and returns its view.

GET  /assignments?owner=&role=&archived=&all=&limit=&offset=    the assignments not archived (by default), newest first, a page of them and
                                                            how many match
GET  /assignments/{key}                                          an assignment (its name or `assignment:<id>`): its current session, all its sessions
GET  /assignments/{key}/persona                                  who speaks in a session whose owner is `key` (`assignment:<id>`, not a name): its agent's name, face and function,
                                                            a read of its file, which the console reads once; null when no agent owns it (the Director, a
                                                            session), 404 when it names an assignment there is none of
GET  /agents                                                every agent declared (the core's, the instance's) or played, each with its
                                                            assignments and what they cost: a read of files, which the console reads once
GET  /agents/{id}                                           one agent: its identity, its assignments each with its version, its versions,
                                                            the comparison of each post it holds, its learnings and what they proposed:
                                                            a read of its file, which the console reads once
GET  /agents/{id}/costs?since=&until=&version=              what a session of it costs: mean, median, p90, histogram, the days' series,
                                                            over the last 30 days unless `since`/`until` (days) say otherwise (`since=`
                                                            empty: from the first session); the console reads it when its window changes
POST /agents/{id}/learn                                     the Director asks it to learn from the assignments the body chooses
                                                            (ADR 0042, D8): a learning born; 409 when there is nothing to read
POST /agents/{id}/conversations                             the Director says something to the agent, in one of its conversations
                                                            (ADR 0050): the newest not archived, the one `conversation` names, or a
                                                            `new` one; its page lists them (`conversations`); 404 when unknown, 409 paused
POST /agents/{id}/proposals/{n}/accept                      the Director accepts a proposal: `agents/<id>.toml` written in the instance's
                                                            repository; 409 when decided, or the file changed since it was proposed
POST /agents/{id}/proposals/{n}/refuse                      the Director refuses it: nothing written
GET  /agents/{id}/face                                      the image its persona names, in the instance's repository; 404 when it names
                                                            none or there is none, 422 when it names no image or a file outside

An assignment is spoken to through the brick of its owner, which makes it born when it has to."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from debussy.agent import AgentCosts, AgentDetail, AgentListing, AgentPersona, AgentProposal, AssignmentDetail, AssignmentListing, Learning
from debussy.build import Debussy
from debussy.kernel.caller import DIRECTOR
from debussy.session import Told
from debussy_gateway.instance import SHOWN
from debussy_gateway.session import Upload


class Talk(BaseModel):
    text: str = ""
    files: list[Upload] = []
    conversation: str = ""
    new: bool = False


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(tags=["assignments"])

    @r.get("/assignments", response_model=AssignmentListing)
    def list_assignments(
        owner: str = "",
        role: str = "",
        archived: bool = False,
        all: bool = False,
        limit: int = Query(50, ge=0, le=200),
        offset: int = Query(0, ge=0),
    ) -> AssignmentListing:
        return bricks().assignments.list(owner=owner, role=role, archived=None if all else archived, limit=limit, offset=offset)

    @r.get("/assignments/{key}", response_model=AssignmentDetail)
    def get_assignment(key: str) -> AssignmentDetail:
        return bricks().assignments.get(key)

    @r.get("/assignments/{key}/persona", response_model=AgentPersona | None)
    def assignment_persona(key: str) -> AgentPersona | None:
        return bricks().assignments.persona(key)

    @r.get("/agents", response_model=AgentListing)
    def list_declared_agents() -> AgentListing:
        return bricks().assignments.agents()

    @r.get("/agents/{id}", response_model=AgentDetail)
    def get_agent(id: str) -> AgentDetail:
        return bricks().assignments.agent(id)

    @r.get("/agents/{id}/costs", response_model=AgentCosts)
    def agent_costs(id: str, since: str | None = None, until: str | None = None, version: int | None = Query(None, ge=1)) -> AgentCosts:
        return bricks().assignments.costs(id, since, until, version)

    @r.post("/agents/{id}/learn", response_model=Told, status_code=201)
    def learn(id: str, body: Learning) -> Told:
        return bricks().assignments.learn(id, body, DIRECTOR)

    @r.post("/agents/{id}/conversations", response_model=Told, status_code=201)
    def converse(id: str, body: Talk) -> Told:
        return bricks().assignments.converse(
            id, body.text, DIRECTOR, conversation=body.conversation, new=body.new, files=[f.attachment() for f in body.files]
        )

    @r.post("/agents/{id}/proposals/{n}/accept", response_model=AgentProposal)
    def accept_proposal(id: str, n: int) -> AgentProposal:
        return bricks().assignments.decide(id, n, True, DIRECTOR)

    @r.post("/agents/{id}/proposals/{n}/refuse", response_model=AgentProposal)
    def refuse_proposal(id: str, n: int) -> AgentProposal:
        return bricks().assignments.decide(id, n, False, DIRECTOR)

    @r.get("/agents/{id}/face", response_class=FileResponse, responses={200: {"content": {"image/*": {}}}})
    def agent_face(id: str) -> FileResponse:
        return FileResponse(bricks().assignments.face(id), headers=SHOWN)

    return r
