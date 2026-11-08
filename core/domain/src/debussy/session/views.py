"""views: the requests and the views of the Session brick, as pydantic models: what crosses its interface. The CLI prints them,
the gateway serves them as JSON, the console mirrors them (`core/console/layers/session/app/utils/sessions.ts`). A malformed request
is a `pydantic.ValidationError` (the edges make it exit 2, HTTP 422), before the brick is reached."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from debussy.session import model as d
from debussy.session.model import Effort, Listed, Message, MessageState, Run, RunStatus, SessionStatus


class Start(BaseModel):
    """What a session is started with. Given only for a name that does not exist yet (or whose session is archived)."""

    cwd: str = ""
    model: str = ""  # empty: the instance's default model
    effort: Effort = ""  # empty: Claude's own default
    role: str = ""  # free text until the Agent brick defines roles
    thread: str = ""
    owner: str = ""  # director | external | session:<name> | card:<id> | board:<id>; empty: derived from the caller

    @field_validator("owner")
    @classmethod
    def _owner(cls, v: str) -> str:
        if v:
            d.parse_owner(v)
        return v


class Tell(BaseModel):
    name: str = ""  # a name, a uuid or a prefix; empty with `start`: the brick names the session
    text: str = Field(min_length=1)
    start: Start | None = None


class RunView(BaseModel):
    id: str
    n: int
    status: RunStatus
    started_at: str
    ended_at: str | None = None
    cost_usd: float | None = None
    turns: int | None = None
    result: str = ""
    stop_reason: str = ""

    @classmethod
    def of(cls, r: Run) -> RunView:
        return cls(
            id=r.id,
            n=r.n,
            status=r.status,
            started_at=r.started_at,
            ended_at=r.ended_at,
            cost_usd=r.cost_usd,
            turns=r.turns,
            result=r.result,
            stop_reason=r.stop_reason,
        )


class MessageView(BaseModel):
    id: int | None
    at: str
    sender: str
    body: str
    state: MessageState
    run: str = ""

    @classmethod
    def of(cls, m: Message) -> MessageView:
        return cls(id=m.id, at=m.at, sender=m.sender, body=m.body, state=m.state, run=m.run)


class StepView(BaseModel):
    kind: str
    text: str


class SessionView(BaseModel):
    id: str
    name: str
    status: SessionStatus
    started_at: str
    ended_at: str | None = None
    owner: str = "director"
    requester: str = "director"
    role: str = ""
    thread: str = ""
    cwd: str = ""
    model: str = ""
    effort: Effort = ""
    cost_usd: float = 0.0
    runs: int = 0
    pending: int = 0
    archived: bool = False
    archived_reason: str = ""

    @classmethod
    def of(cls, x: Listed) -> SessionView:
        s = x.entry
        return cls(
            id=s.id,
            name=s.name,
            status=s.status,
            started_at=s.started_at,
            ended_at=s.ended_at,
            owner=d.label(s.owner.kind, s.owner.ref, x.owner_name),
            requester=d.label(s.requester.kind, s.requester.ref, x.requester_name),
            role=s.role,
            thread=s.thread,
            cwd=s.cwd,
            model=s.model,
            effort=s.effort,
            cost_usd=s.cost_usd,
            runs=x.runs,
            pending=x.pending,
            archived=s.archived,
            archived_reason=s.archived_reason,
        )


class Detail(BaseModel):
    session: SessionView
    runs: list[RunView]
    messages: list[MessageView]
    steps: list[StepView] = []


class Capacity(BaseModel):
    running: int
    cap: int
    waiting: int
    paused: bool = False


class Listing(BaseModel):
    sessions: list[SessionView]
    capacity: Capacity


class Told(BaseModel):
    outcome: Literal["started", "resumed", "queued", "held"]
    session: str
    name: str
    run: str = ""
    n: int = 0
    why: str = ""


class Stopped(BaseModel):
    session: str
    name: str
    killed: str = ""  # the run stopped, if one was going


class Archived(BaseModel):
    session: str
    name: str
    archived_at: str


class Swept(BaseModel):
    settled: int = 0
    delivered: int = 0


STATUSES = d.SESSION_STATUSES
