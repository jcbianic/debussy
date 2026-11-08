"""views: the requests and the views of the Session brick, as pydantic models: what crosses its interface. The CLI prints them,
the gateway serves them as JSON, the console mirrors them (`core/console/layers/session/app/utils/sessions.ts`)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from debussy.session import model as d
from debussy.session.model import Message, Run, SessionEntry


class Start(BaseModel):
    """What a session is started with. Given only for a name that does not exist yet."""

    cwd: str = ""
    model: str = ""
    effort: str = ""  # low | medium | high | xhigh | max; empty: Claude's own default
    thread: str = ""


class Tell(BaseModel):
    name: str
    text: str = Field(min_length=1)
    start: Start | None = None
    fresh: bool = False  # a new Claude session under a name whose previous one is closed


class Stop(BaseModel):
    reason: str = ""  # given, it also closes the session


class RunView(BaseModel):
    id: str
    n: int
    status: str
    started_at: str
    ended_at: str | None = None
    cost_usd: float | None = None
    turns: int | None = None
    result: str = ""
    requested_by: str = ""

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
            requested_by=r.requested_by.sender,
        )


class MessageView(BaseModel):
    id: int | None
    at: str
    sender: str
    body: str
    state: str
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
    status: str
    started_at: str
    ended_at: str | None = None
    cwd: str = ""
    model: str = ""
    cost_usd: float = 0.0
    owner: str = ""
    thread: str = ""
    runs: int = 0
    pending: int = 0
    closed: bool = False
    closed_reason: str = ""
    effort: str = ""

    @classmethod
    def of(cls, s: SessionEntry, runs: int = 0, pending: int = 0) -> SessionView:
        return cls(
            id=s.id,
            name=s.name,
            status=s.status,
            started_at=s.started_at,
            ended_at=s.ended_at,
            cwd=s.cwd,
            model=s.model,
            cost_usd=s.cost_usd,
            owner=s.owner.sender,
            thread=s.thread,
            runs=runs,
            pending=pending,
            closed=s.closed,
            closed_reason=s.closed_reason,
            effort=s.effort,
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
    """`outcome`: started | resumed | queued | held."""

    outcome: str
    session: str
    name: str
    run: str = ""
    n: int = 0
    why: str = ""


class Stopped(BaseModel):
    session: str
    name: str
    killed: str = ""  # the run stopped, if one was going
    closed: bool = False


class Swept(BaseModel):
    settled: int = 0
    delivered: int = 0


STATUSES = d.SESSION_STATUSES
