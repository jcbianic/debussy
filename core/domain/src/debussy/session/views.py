"""views: the requests and the views of the Session brick, as pydantic models: what crosses its interface. The CLI prints them,
the gateway serves them as JSON, the console mirrors them (`core/console/layers/session/app/utils/sessions.ts`)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from debussy.session import model as d
from debussy.session import tree as t
from debussy.session.model import Message, Run, SessionEntry


class Start(BaseModel):
    """What a session is started with. Given only for a name that does not exist yet."""

    cwd: str = ""
    model: str = ""
    effort: str = ""  # low | medium | high | xhigh | max; empty: Claude's own default
    thread: str = ""
    title: str = ""  # what the session is for, in a few words
    role: str = ""  # the part it plays (po, architect, implementer…)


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
    def of(cls, r: Run, requested_by: str = "") -> RunView:
        return cls(
            id=r.id,
            n=r.n,
            status=r.status,
            started_at=r.started_at,
            ended_at=r.ended_at,
            cost_usd=r.cost_usd,
            turns=r.turns,
            result=r.result,
            requested_by=requested_by or r.requested_by.sender,
        )


class MessageView(BaseModel):
    id: int | None
    at: str
    sender: str
    body: str
    state: str
    run: str = ""

    @classmethod
    def of(cls, m: Message, sender: str = "") -> MessageView:
        return cls(id=m.id, at=m.at, sender=sender or m.sender, body=m.body, state=m.state, run=m.run)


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
    title: str = ""
    role: str = ""

    @classmethod
    def of(cls, s: SessionEntry, runs: int = 0, pending: int = 0, owner: str = "") -> SessionView:
        return cls(
            id=s.id,
            name=s.name,
            status=s.status,
            started_at=s.started_at,
            ended_at=s.ended_at,
            cwd=s.cwd,
            model=s.model,
            cost_usd=s.cost_usd,
            owner=owner or s.owner.sender,
            thread=s.thread,
            runs=runs,
            pending=pending,
            closed=s.closed,
            closed_reason=s.closed_reason,
            effort=s.effort,
            title=s.title,
            role=s.role,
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


class TreeRun(BaseModel):
    n: int
    status: str
    started_at: str
    ended_at: str | None = None
    cost_usd: float | None = None
    result: str = ""


class TreeNode(BaseModel):
    """A session of the tree. `owner` is a session id, or `director`, or an engine entry; `owner_name` is what to show."""

    id: str
    name: str
    title: str = ""
    role: str = ""
    status: str
    closed: bool = False
    owner: str
    owner_name: str
    depth: int
    started_at: str
    ended_at: str | None = None
    cost_usd: float = 0.0
    runs: list[TreeRun] = []


class TreeMessage(BaseModel):
    """Something told to a session of the tree, word for word. `sender` is a session id or a word (`director`, an engine entry);
    `sender_run` the run of that session live when it was said (deduced, not stored); `run` the run that read it (None while pending)."""

    id: int
    at: str
    sender: str
    sender_name: str
    sender_run: int | None = None
    session: str
    run: int | None = None
    state: str
    delivered_at: str | None = None
    body: str


class Tree(BaseModel):
    """The tree of a session, from its root, depth first; `focus` is the session asked for; `partial` when the bound cut it."""

    root: str
    focus: str
    sessions: list[TreeNode]
    messages: list[TreeMessage]
    partial: bool = False

    @classmethod
    def of(cls, f: t.Family) -> Tree:
        return cls(
            root=f.root,
            focus=f.focus,
            sessions=[
                TreeNode(
                    id=b.entry.id,
                    name=b.entry.name,
                    title=b.entry.title,
                    role=b.entry.role,
                    status=b.entry.status,
                    closed=b.entry.closed,
                    owner=b.owner,
                    owner_name=b.owner_name,
                    depth=b.depth,
                    started_at=b.entry.started_at,
                    ended_at=b.entry.ended_at,
                    cost_usd=b.entry.cost_usd,
                    runs=[
                        TreeRun(n=r.n, status=r.status, started_at=r.started_at, ended_at=r.ended_at, cost_usd=r.cost_usd, result=r.result)
                        for r in b.runs
                    ],
                )
                for b in f.branches
            ],
            messages=[
                TreeMessage(
                    id=x.message.id or 0,
                    at=x.message.at,
                    sender=x.message.sender,
                    sender_name=x.sender_name,
                    sender_run=x.sender_run,
                    session=x.message.session,
                    run=x.run,
                    state=x.message.state,
                    delivered_at=x.message.delivered_at,
                    body=x.message.body,
                )
                for x in f.said
            ],
            partial=f.partial,
        )


STATUSES = d.SESSION_STATUSES
