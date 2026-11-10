"""views: what crosses the Agent brick's interface. The requests (`Birth`, `AssignmentTell`) are validated once here; the answers are
`View`s, read from the brick's dataclasses by attribute. An agent's sessions are Session's own views, as Session answers them."""

from __future__ import annotations

from collections.abc import Mapping

from pydantic import BaseModel, ConfigDict, field_validator

from debussy.agent import model as d
from debussy.agent.identity import Agent
from debussy.kernel.caller import key, shown
from debussy.kernel.text import checked_title
from debussy.kernel.views import View
from debussy.session import Attachment, SessionView


class Birth(BaseModel):
    """What an agent is born with: its role, its owner, where its sessions work, and its brief, what its first session is told before
    the first message (what it works on). Its role is the core's declaration (`default`, from the brick that bears it), completed by
    the instance's (`agents/<id>.toml`), then by `over` (the brick above's own files), field by field (ADR 0032)."""

    role: str
    owner: str = "director"  # director | assignment:<id> | <kind>:<ref> of a brick above
    title: str = ""
    cwd: str = ""
    brief: str = ""
    default: Agent | None = None  # the core's declaration of the role; None: the core declares none
    over: Agent | None = None  # what the brick above declares over the instance's; None: nothing

    model_config = ConfigDict(extra="forbid")  # a model or an effort is the role's, not the birth's

    @field_validator("role")
    @classmethod
    def _role(cls, v: str) -> str:
        return d.checked_role(v)

    @field_validator("owner")
    @classmethod
    def _owner(cls, v: str) -> str:
        d.parse_owner(v)
        return v.strip()

    @field_validator("title")
    @classmethod
    def _title(cls, v: str) -> str:
        return checked_title(v)


class AssignmentTell(BaseModel):
    """A message to an agent: by its name (or `assignment:<id>`), and with `birth`, born first if there is none of that name. Without a
    name, a birth makes a new agent, named by the brick. The text may be empty when the agent's brief says it all."""

    name: str = ""
    text: str = ""
    birth: Birth | None = None
    files: list[Attachment] = []  # attached to the message, as `Tell.files`


class AssignmentView(View):
    id: int
    key: str  # `assignment:<id>`: what a link follows and an owner names
    name: str
    role: str
    owner: str
    owner_name: str
    requester: str
    requester_name: str
    title: str = ""
    model: str = ""
    effort: str = ""
    cwd: str = ""
    born_at: str
    current: SessionView | None = None  # its current session (`Sessions.held`), None while it has none
    sessions: int = 0
    cost_usd: float = 0.0  # what all its sessions cost
    archived: bool = False  # all its sessions are

    @classmethod
    def of(cls, x: d.Listed, names: Mapping[str, str], current: SessionView | None) -> AssignmentView:
        """`names`: the sessions' names, by id, for its requester; `current`: its current session, as Session picks it."""
        a = x.entry
        assert a.id is not None
        return cls(
            id=a.id,
            key=f"assignment:{a.id}",
            name=a.name,
            role=a.role,
            owner=key(a.owner),
            owner_name=x.owner_name or key(a.owner),  # an agent owner by its name
            requester=key(a.requester),
            requester_name=shown(a.requester, names),
            title=a.title,
            model=a.model,
            effort=a.effort,
            cwd=a.cwd,
            born_at=a.born_at,
            current=current,
            sessions=x.sessions,
            cost_usd=x.cost_usd,
            archived=x.archived,
        )


class AssignmentDetail(View):
    assignment: AssignmentView
    sessions: list[SessionView] = []  # all its sessions, newest first


class Owned(View):
    """What an owner has through its assignments: its assignments, archived ones too, and all their sessions, newest first."""

    assignments: list[AssignmentView] = []
    sessions: list[SessionView] = []

    def assignment(self, role: str = "", *, name: str = "") -> AssignmentView | None:
        """Its assignment in `role`, of `name`, each when given: the one not archived first, then the newest."""
        mine = (a for a in self.assignments if role in ("", a.role) and name in ("", a.name))
        found = sorted(mine, key=lambda a: a.archived)
        return found[0] if found else None

    def current(self, role: str = "", *, name: str = "") -> SessionView | None:
        """The current session of its assignment in `role`, of `name`, each when given."""
        a = self.assignment(role, name=name)
        return a.current if a is not None else None


class AssignmentListing(View):
    assignments: list[AssignmentView]
    total: int


class AgentView(View):
    """A role as the instance reads it: the core's declaration completed by the instance's, field by field (ADR 0032), and what the
    registry says of it. A field nobody writes is empty."""

    id: str
    declared_by: list[str]  # `core` and/or `instance`, in the order that completes it
    name: str = ""  # its persona's
    face: str = ""  # a relative path in the instance's repository: the image the gateway serves (`Assignments.face`)
    personality: str = ""
    instructions: str = ""
    model: str = ""
    effort: str = ""
    skills: list[str] = []
    allowed_tools: list[str] = []
    disallowed_tools: list[str] = []
    function: str = ""  # the post it may hold (ADR 0042, D4); empty: none, it takes only delegations
    error: str = ""  # why the instance's file does not read: the role is then shown as the core declares it
    assignments: int = 0  # the assignments that have this role, archived ones too
    cost_usd: float = 0.0  # what all their sessions cost

    @classmethod
    def of(cls, id: str, core: Agent | None, instance: Agent | None, error: str, assignments: int, cost_usd: float) -> AgentView:
        """The role `id` as the core and the instance declare it (None: not declared there), the core's completed by the instance's."""
        r = (core or Agent(id)).over(instance)
        return cls(
            id=id,
            declared_by=[w for w, x in (("core", core), ("instance", instance)) if x is not None],
            name=r.persona.name or "",
            face=r.persona.face or "",
            personality=r.persona.personality or "",
            instructions=(r.instructions or "").strip(),
            model=r.model or "",
            effort=r.effort or "",
            skills=list(r.skills or ()),
            allowed_tools=list(r.allowed_tools or ()),
            disallowed_tools=list(r.disallowed_tools or ()),
            function=r.function or "",
            error=error,
            assignments=assignments,
            cost_usd=cost_usd,
        )


class AgentListing(View):
    agents: list[AgentView]


class AgentAssignment(AssignmentView):
    """An assignment as its agent's page shows it: with the version of the agent it was born of."""

    version: int  # its `AgentVersion.number`


class AgentVersion(View):
    """A version of an agent (ADR 0042, D2): its instructions and its permissions when an assignment was born (`model.fingerprint`), with
    how many assignments were born of it and what they cost, always shown together (D9)."""

    number: int  # 1: the first it was born of
    fingerprint: str
    since: str  # when the first assignment of it was born
    declared: bool  # the agent as the core and the instance declare it now: an assignment born now, that no brick above completes, is of it
    assignments: int
    cost_usd: float

    @classmethod
    def of(cls, v: d.Version, declared: str) -> AgentVersion:
        """`declared`: the fingerprint of the agent as declared now, empty when nobody declares it or its file does not read."""
        return cls(
            number=v.number,
            fingerprint=v.fingerprint,
            since=v.since,
            declared=v.fingerprint == declared,
            assignments=len(v.assignments),
            cost_usd=v.cost_usd,
        )


class AgentPost(View):
    """A post an agent holds (ADR 0042, D3), as the brick above that gives it says it: where (`scope`, an opaque `<kind>:<ref>`, and
    `scope_name`, what a person reads), which post, of which function, its weight there and its share of the post's assignments (%)."""

    scope: str
    scope_name: str
    post: str
    function: str
    weight: int
    share: int


class PostHolder(BaseModel):
    """An agent at a post, as the brick above that gives it says it: its weight, and its share of the post's assignments (%)."""

    agent: str
    weight: int
    share: int


class OwnerWork(BaseModel):
    """What a brick above says of an owner's work, the work of its assignments: how it ended (`outcome`, a word of that brick, ""
    until it ended) and how many times the Director stepped in."""

    owner: str  # <kind>:<ref> of the brick above
    outcome: str = ""
    interventions: int = 0


class PostWork(BaseModel):
    """A post's work, as the brick above that gives it says it (ADR 0042, D9): where and which post (as `AgentPost` says it), its
    holders, and the owners whose assignments are the post's, the same work for each of them."""

    scope: str
    scope_name: str
    post: str
    function: str
    holders: list[PostHolder] = []
    owners: list[OwnerWork] = []


class Tallied(View):
    """Assignments of a post tallied (`model.tally`): how many, how many ended and how (by outcome), and over those that ended, the mean
    of their cost (their trees', delegations included), of their duration (the time a run of their tree went, in seconds) and of the
    Director's interventions. A mean is always shown with the number it is taken on (`finished`)."""

    assignments: int
    finished: int
    outcomes: dict[str, int]
    cost_usd: float
    work_s: int
    interventions: float


class ComparedVersion(Tallied):
    """A version of an agent at a post, and its assignments there tallied."""

    number: int  # its `AgentVersion.number`


class ComparedAgent(Tallied):
    """An agent at a post, its assignments there tallied, and by version, newest first. One that no longer holds the post, but whose
    assignments are among its own, has a weight and a share of 0."""

    agent: str
    name: str  # its persona's; empty: none
    weight: int
    share: int
    versions: list[ComparedVersion] = []


class PostComparison(View):
    """The agents of a post compared on its assignments (ADR 0042, D9): its holders in the post's order, then those it no longer holds."""

    scope: str
    scope_name: str
    post: str
    function: str
    agents: list[ComparedAgent] = []


class AgentComparisons(View):
    """The agents of each post an agent holds compared, as `Assignments.compared` answers them."""

    posts: list[PostComparison] = []


class AgentDetail(View):
    """One agent: its identity as the core and the instance declare it, its assignments (archived ones too) and its versions, newest
    first. An agent nobody declares (`agent.declared_by` empty: its file is gone, or a brick above alone declares it) is read by its
    assignments."""

    agent: AgentView
    posts: list[AgentPost] = []  # where it holds a post, as the bricks above give them
    assignments: list[AgentAssignment] = []
    versions: list[AgentVersion] = []
    comparisons: list[PostComparison] = []  # the agents of each post it holds compared, as the bricks above give their work
