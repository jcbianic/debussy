"""agent: the Agent brick over HTTP. Each route calls `Assignments` and returns its view.

GET  /assignments?owner=&role=&archived=&all=&limit=&offset=    the assignments not archived (by default), newest first, a page of them and
                                                            how many match
GET  /assignments/{key}                                          an assignment (its name or `assignment:<id>`): its current session, all its sessions
GET  /agents                                                every agent declared (the core's, the instance's), each with its assignments
                                                            and what they cost: a read of files, which the console reads once

An assignment is spoken to through the brick of its owner, which makes it born when it has to."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Query

from debussy.agent import AgentListing, AssignmentDetail, AssignmentListing
from debussy.build import Debussy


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

    @r.get("/agents", response_model=AgentListing)
    def list_declared_agents() -> AgentListing:
        return bricks().assignments.agents()

    return r
