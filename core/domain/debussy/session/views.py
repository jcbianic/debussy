"""views: the requests and the views of the Session brick, as pydantic models: what crosses its interface. The CLI prints them,
the gateway serves them as JSON, the console reads them through the types generated from the gateway's OpenAPI. A malformed request
is a `pydantic.ValidationError` (the edges make it exit 2, HTTP 422), before the brick is reached.

A party (an owner, a requester, a message's sender) is two fields everywhere, `x` and `x_name`: its key, what a link follows and a
filter matches (`model.key`: a session by its id, `director`, `ticket:12`…), and what a person reads (`model.shown`)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from debussy.kernel.views import View
from debussy.session import model as d
from debussy.session import tree as t
from debussy.session.model import Effort, Listed, Message, MessageState, Run, RunStatus, SessionStatus
from debussy.session.trace import Digest, RunTrace
from debussy.session.workspace import Workspace


class Start(BaseModel):
    """What a session is started with. Given only for a name that does not exist yet (or whose session is archived)."""

    cwd: str = ""
    model: str = ""  # empty: the instance's default model
    effort: Effort = ""  # empty: Claude's own default
    role: str = ""  # free text until the Agent brick defines roles
    title: str = ""  # what the session is for, in a few words, for a human
    thread: str = ""
    owner: str = ""  # director | external | session:<name> | <kind>:<ref> of another brick; empty: derived from the caller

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


class ToolView(View):
    name: str
    arg: str = ""
    output: str = ""
    ok: bool = True


class RunView(View):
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


class MessageView(View):
    id: int | None
    at: str
    sender: str  # its key: a session's id, `director`, `engine:sweep`
    sender_name: str
    body: str
    state: MessageState
    run: str = ""

    @classmethod
    def of(cls, m: Message, names: Mapping[str, str]) -> MessageView:
        return cls(id=m.id, at=m.at, sender=d.key(m.by), sender_name=d.shown(m.by, names), body=m.body, state=m.state, run=m.run)


class StepView(View):
    kind: str
    text: str


class SessionView(View):
    id: str
    name: str
    status: SessionStatus
    started_at: str
    ended_at: str | None = None
    owner: str = "director"
    owner_name: str = "director"
    requester: str = "director"
    requester_name: str = "director"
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
            owner=d.key(s.owner),
            owner_name=d.shown(s.owner, {s.owner.ref: x.owner_name} if x.owner_name else {}),
            requester=d.key(s.requester),
            requester_name=d.shown(s.requester, {s.requester.ref: x.requester_name} if x.requester_name else {}),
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


class Detail(View):
    session: SessionView
    runs: list[RunView]
    messages: list[MessageView]
    steps: list[StepView] = []


class WorkspaceView(View):
    repo: str = ""
    branch: str = ""
    cwd: str = ""
    linked: bool = False


class ChangeView(View):
    path: str
    kind: Literal["edit", "write"]
    added: int
    removed: int
    run: int
    diff: list[str]


class SkillView(View):
    name: str
    count: int
    runs: list[int]


class ConnectorView(View):
    name: str
    status: str
    calls: int


class ToolCount(View):
    name: str
    uses: int


class AccessView(View):
    mode: str
    tools: list[ToolCount]


class ContextView(View):
    used: int
    window: int


class TracedRun(View):
    """What one run did on the way: what it said, and the tools it called (with what they answered)."""

    id: str
    n: int
    says: list[str]
    tools: list[ToolView]


class Trace(View):
    """What a session's runs did, read from their streams (`Sessions.trace`): each run's words and tools, and what they add up to:
    where it works, the files changed, the skills, the connectors, the permission mode and the tools, how full the context is."""

    session: str
    runs: list[TracedRun]
    workspace: WorkspaceView
    changes: list[ChangeView] = []
    skills: list[SkillView] = []
    connectors: list[ConnectorView] = []
    access: AccessView | None = None
    context: ContextView | None = None

    @classmethod
    def of(cls, session: str, runs: Sequence[tuple[Run, RunTrace]], workspace: Workspace, digest: Digest) -> Trace:
        return cls(
            session=session,
            runs=[
                TracedRun(
                    id=r.id,
                    n=r.n,
                    says=list(rt.says),
                    tools=[ToolView(name=c.name, arg=c.arg, output=c.output, ok=c.ok) for c in rt.calls],
                )
                for r, rt in runs
            ],
            workspace=WorkspaceView(repo=workspace.repo, branch=workspace.branch, cwd=workspace.cwd, linked=workspace.linked),
            changes=[
                ChangeView(
                    path=c.path, kind="write" if c.kind == "write" else "edit", added=c.add, removed=c.dele, run=c.run, diff=list(c.diff)
                )
                for c in digest.changes
            ],
            skills=[SkillView(name=s.name, count=s.count, runs=list(s.runs)) for s in digest.skills],
            connectors=[ConnectorView(name=c.name, status=c.status, calls=c.calls) for c in digest.connectors],
            access=AccessView(mode=digest.mode, tools=[ToolCount(name=n, uses=u) for n, u in digest.tools])
            if digest.mode or digest.tools
            else None,
            context=ContextView(used=digest.usage.used, window=digest.usage.window) if digest.usage.used else None,
        )


class Capacity(View):
    running: int
    cap: int
    waiting: int
    paused: bool = False


class Summary(View):
    """The state of the sessions, whatever a list narrows: how many not archived are in each status, what the runs of the last day
    and of the last week cost."""

    statuses: dict[str, int] = {}
    spent_day: float = 0.0
    spent_week: float = 0.0


class Listing(View):
    sessions: list[SessionView]  # the page asked for
    capacity: Capacity
    total: int = 0  # how many sessions match, whatever the page
    summary: Summary = Summary()


class Told(View):
    outcome: Literal["started", "resumed", "queued", "held"]
    session: str
    name: str
    run: str = ""
    n: int = 0
    why: str = ""


class Stopped(View):
    session: str
    name: str
    killed: str = ""  # the run stopped, if one was going


class Archived(View):
    session: str
    name: str
    archived_at: str


class Swept(View):
    settled: int = 0
    delivered: int = 0


class TreeRun(View):
    n: int
    status: RunStatus
    started_at: str
    ended_at: str | None = None
    cost_usd: float | None = None
    result: str = ""


class TreeNode(View):
    """A session of the tree. `owner` is its owner's key (the owner session's id, `director`…), `owner_name` what to show; `link` the
    index in `Tree.links` of the link to its owner, when its owner is in the tree."""

    id: str
    name: str
    title: str = ""
    role: str = ""
    status: SessionStatus
    archived: bool = False
    owner: str
    owner_name: str
    depth: int
    started_at: str
    ended_at: str | None = None
    cost_usd: float = 0.0
    runs: list[TreeRun] = []
    link: int | None = None


class TreeMessage(View):
    """Something told to a session of the tree, word for word. `sender` is its sender's key (a session's id, `director`, an engine
    entry); `sender_run` the run of that session live when it was said (deduced, not stored); `run` the run that read it (None while
    pending); `link` the index in `Tree.links` of the link it belongs to (None: said outside any link)."""

    id: int
    at: str
    sender: str
    sender_name: str
    sender_run: int | None = None
    session: str
    run: int | None = None
    state: MessageState
    delivered_at: str | None = None
    body: str
    link: int | None = None


class TreeLinkStep(View):
    """One step of a link: a message (`message`, its id in `Tree.messages`) or the result of a run of the sub-session (`run`, its n)."""

    at: str
    message: int | None = None
    run: int | None = None


class TreeLink(View):
    """What a sub-session (`session`) and its owner (`owner`) said to each other, in order: the messages both ways and the results of
    the sub-session's runs. `down` counts the messages from the owner, `up` those to it, `results` the runs that ended with a result."""

    owner: str
    session: str
    steps: list[TreeLinkStep]
    down: int
    up: int
    results: int


class Tree(View):
    """The tree of a session, from its root, depth first; `focus` is the session asked for; `partial` when the bound cut it; `links`
    in the tree's order, one per sub-session whose owner is in the tree."""

    root: str
    focus: str
    sessions: list[TreeNode]
    messages: list[TreeMessage]
    links: list[TreeLink]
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
                    link=b.link,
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
                    link=x.link,
                )
                for x in f.said
            ],
            links=[
                TreeLink(
                    owner=k.owner,
                    session=k.session,
                    steps=[TreeLinkStep(at=x.at, message=x.message, run=x.run) for x in k.steps],
                    down=k.down,
                    up=k.up,
                    results=k.results,
                )
                for k in f.links
            ],
            partial=f.partial,
        )
