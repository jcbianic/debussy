"""agent: the Agent brick over HTTP. Each route calls `Agents` and returns its view.

GET  /agents?owner=&role=&archived=&all=&limit=&offset=    the agents not archived (by default), newest first, a page of them and
                                                            how many match
GET  /agents/{key}                                          an agent (its name or `agent:<id>`): its current session, all its sessions
GET  /roles                                                 every role declared (the core's, the instance's), each with its agents
                                                            and what they cost: a read of files, which the console reads once

An agent is spoken to through the brick of its owner, which makes it born when it has to."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Query

from debussy.agent import AgentDetail, AgentListing, RoleListing
from debussy.build import Debussy


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(tags=["agents"])

    @r.get("/agents", response_model=AgentListing)
    def list_agents(
        owner: str = "",
        role: str = "",
        archived: bool = False,
        all: bool = False,
        limit: int = Query(50, ge=0, le=200),
        offset: int = Query(0, ge=0),
    ) -> AgentListing:
        return bricks().agents.list(owner=owner, role=role, archived=None if all else archived, limit=limit, offset=offset)

    @r.get("/agents/{key}", response_model=AgentDetail)
    def get_agent(key: str) -> AgentDetail:
        return bricks().agents.get(key)

    @r.get("/roles", response_model=RoleListing)
    def list_roles() -> RoleListing:
        return bricks().agents.roles()

    return r
