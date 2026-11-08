"""views: the requests and the views of the Session brick, as pydantic models: what crosses its interface. The CLI prints them,
the gateway serves them as JSON, the console mirrors them (`core/console/layers/session/app/utils/sessions.ts`). A malformed request
is a `pydantic.ValidationError` (the edges make it exit 2, HTTP 422), before the brick is reached."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from debussy.session import model as d
from debussy.session import tree as t
from debussy.session.model import Effort, Listed, Message, MessageState, Run, RunStatus, SessionStatus
from debussy.session.trace import Digest, Trace
from debussy.session.workspace import Workspace


class Start(BaseModel):
    """What a session is started with. Given only for a name that does not exist yet (or whose session is archived)."""

    cwd: str = ""
    model: str = ""  # empty: the instance's default model
    effort: Effort = ""  # empty: Claude's own default
    role: str = ""  # free text until the Agent brick defines roles
    title: str = ""  # what the session is for, in a few words, for a human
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


class ToolView(BaseModel):
    name: str
    arg: str = ""
    output: str = ""
    ok: bool = True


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
    says: list[str] = []  # in `get(full=True)` only: what the run said on the way, and the tools it called
    tools: list[ToolView] = []

    @classmethod
    def of(cls, r: Run, trace: Trace | None = None) -> RunView:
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
            says=list(trace.says) if trace else [],
            tools=[ToolView(name=c.name, arg=c.arg, output=c.output, ok=c.ok) for c in trace.calls] if trace else [],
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
    title: str = ""
    thread: str = ""
    cwd: str = ""
    model: str = ""
    effort: Effort = ""
    cost_usd: float = 0.0
    runs: int = 0
    pending: int = 0
    sub_sessions: int = 0  # its sub-sessions not archived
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
            title=s.title,
            thread=s.thread,
            cwd=s.cwd,
            model=s.model,
            effort=s.effort,
            cost_usd=s.cost_usd,
            runs=x.runs,
            pending=x.pending,
            sub_sessions=x.sub_sessions,
            archived=s.archived,
            archived_reason=s.archived_reason,
        )


class WorkspaceView(BaseModel):
    repo: str = ""
    branch: str = ""
    cwd: str = ""
    linked: bool = False


class ChangeView(BaseModel):
    path: str
    kind: str  # edit | write
    added: int
    removed: int
    run: int
    diff: list[str]


class SkillView(BaseModel):
    name: str
    count: int
    runs: list[int]


class ConnectorView(BaseModel):
    name: str
    status: str
    calls: int


class ToolCount(BaseModel):
    name: str
    uses: int


class AccessView(BaseModel):
    mode: str
    tools: list[ToolCount]


class ContextView(BaseModel):
    used: int
    window: int


class Detail(BaseModel):
    session: SessionView
    runs: list[RunView]
    messages: list[MessageView]
    steps: list[StepView] = []
    # `get(full=True)` only: where it works, what its runs did and added up to (the files changed, the skills, the tools, the connectors,
    # the permission mode, how full the context is)
    workspace: WorkspaceView | None = None
    changes: list[ChangeView] = []
    skills: list[SkillView] = []
    connectors: list[ConnectorView] = []
    access: AccessView | None = None
    context: ContextView | None = None

    @classmethod
    def traced(cls, base: Detail, workspace: Workspace, digest: Digest) -> Detail:
        """`base` with the full trace: the workspace and what the runs add up to."""
        return base.model_copy(
            update={
                "workspace": WorkspaceView(repo=workspace.repo, branch=workspace.branch, cwd=workspace.cwd, linked=workspace.linked),
                "changes": [
                    ChangeView(path=c.path, kind=c.kind, added=c.add, removed=c.dele, run=c.run, diff=list(c.diff)) for c in digest.changes
                ],
                "skills": [SkillView(name=s.name, count=s.count, runs=list(s.runs)) for s in digest.skills],
                "connectors": [ConnectorView(name=c.name, status=c.status, calls=c.calls) for c in digest.connectors],
                "access": AccessView(mode=digest.mode, tools=[ToolCount(name=n, uses=u) for n, u in digest.tools])
                if digest.mode or digest.tools
                else None,
                "context": ContextView(used=digest.usage.used, window=digest.usage.window) if digest.usage.used else None,
            }
        )


class Capacity(BaseModel):
    running: int
    cap: int
    waiting: int
    paused: bool = False


class Summary(BaseModel):
    """The state of the sessions, whatever a list narrows: how many not archived are in each status, what the runs of the last day
    and of the last week cost."""

    statuses: dict[str, int] = {}
    spent_day: float = 0.0
    spent_week: float = 0.0


class Listing(BaseModel):
    sessions: list[SessionView]  # the page asked for
    capacity: Capacity
    total: int = 0  # how many sessions match, whatever the page
    summary: Summary = Summary()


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


class TreeRun(BaseModel):
    n: int
    status: str
    started_at: str
    ended_at: str | None = None
    cost_usd: float | None = None
    result: str = ""


class TreeNode(BaseModel):
    """A session of the tree. `owner` is the id of its owner session, else the owner as a word (`director`, `card:12`); `owner_name` is
    what to show."""

    id: str
    name: str
    title: str = ""
    role: str = ""
    status: str
    archived: bool = False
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
                    archived=b.entry.archived,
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
                    sender=x.sender,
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
