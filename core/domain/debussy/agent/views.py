"""views: what crosses the Agent brick's interface. The requests (`Birth`, `AssignmentTell`) are validated once here; the answers are
`View`s, read from the brick's dataclasses by attribute. An agent's sessions are Session's own views, as Session answers them."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator

from debussy.agent import identity, rewording
from debussy.agent import model as d
from debussy.agent.identity import Agent, Persona
from debussy.agent.learning import Among
from debussy.kernel.caller import key, shown
from debussy.kernel.errors import invalid
from debussy.kernel.text import checked_title
from debussy.kernel.usual import UsualRange
from debussy.kernel.views import UsualRangeView, View
from debussy.session import Attachment, SessionState, SessionView


class Tuning(View):
    """What an owner asks of the agent that takes it, at its birth (ADR 0115): the `harness` its sessions run on, the `model` and the
    `effort` they work with. Each is optional, empty is the agent file's own. The model is a free word, as in the file; the effort one of its
    list. Fixed at creation: nothing edits it."""

    harness: str = ""
    model: str = ""
    effort: str = ""

    model_config = ConfigDict(extra="forbid")

    @field_validator("effort")
    @classmethod
    def _effort(cls, v: str) -> str:
        if v and (why := identity.effort_refusal(v)):
            raise invalid("TUNING", f"effort : {why}")
        return v

    def __bool__(self) -> bool:
        return bool(self.harness or self.model or self.effort)


class Birth(BaseModel):
    """What an agent is born with: its role, its owner, where its sessions work, and its brief, what its first session is told before
    the first message (what it works on). Its role is the instance's declaration alone (`agents/<id>.toml`): nothing completes it (ADR 0067)."""

    role: str
    owner: str = "director"  # director | assignment:<id> | <kind>:<ref> of a brick above
    title: str = ""
    cwd: str = ""
    brief: str = ""
    threshold: int = Field(default=0, ge=0, le=100)  # its post's threshold, in percent of the window (ADR 0042, D6); 0: its post says none
    relief: bool = False  # its post relieves it at its threshold (a steward's: ADR 0042, D5), rather than it starting a new session
    thread: str = ""  # what its owner gives it to hold (ADR 0076, H6), kept at its birth: `steward`, `stage:<state>`, `task:<n>`, `talk`, `about:<agent>`
    runner: str = ""  # the runner its sessions work at (ADR 0106), for good; empty: the Hub's. A delegation and a relief keep their giver's
    read_only: bool = False  # it is launched without the tools that write or delegate (a conversation held at a brick above: ADR 0079)

    tuning: Tuning | None = None  # what its owner asked at its birth (ADR 0115): laid over the role's harness, model and effort

    model_config = ConfigDict(extra="forbid")  # a model or an effort is the role's, or a tuning's, not the birth's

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


class Delegation(BaseModel):
    """What a session of an assignment asks an agent declared, not already in its chain of owners (ADR 0071, D2): `to`, that agent's id; `brief`, what the
    delegation's first session is told before the text (what it works on); `name`, the delegation's, to speak to it again (none: the
    brick names it); `title`, what its sessions are for; `cwd`, the folder its sessions work in, absolute (none: the caller's
    assignment's; ADR 0075 D4)."""

    to: str
    text: str = ""
    brief: str = ""
    name: str = ""
    title: str = ""
    cwd: str = ""

    model_config = ConfigDict(extra="forbid")

    @field_validator("to")
    @classmethod
    def _to(cls, v: str) -> str:
        return d.checked_agent(v.strip())

    @field_validator("title")
    @classmethod
    def _title(cls, v: str) -> str:
        return checked_title(v)


class Learning(BaseModel):
    """What the Director asks an agent to learn from (ADR 0042, D8): the assignments born of its version now, its `last` newest, or all."""

    among: Among = "version"
    last: int = Field(default=5, ge=1, le=100)  # how many, when it is the last ones

    model_config = ConfigDict(extra="forbid")


class Rewording(BaseModel):
    """A draft the Director asks an agent to reword (ADR 0081): its text, the word of the surface it is written on (`brief-form`) and what
    that surface points at (`ticket:7`; empty: nothing), an opaque pointer."""

    draft: str = Field(max_length=50_000)
    surface: str = Field(pattern=f"^{rewording.SURFACE}$")
    about: str = Field(default="", max_length=120, pattern=r"^\S*$")

    model_config = ConfigDict(extra="forbid")


class Reworded(View):
    """The proposal of a rewording's session: `working` while its run goes, `held` while a barrier holds it (`why` says which), `done` with
    the proposed `text`, `failed` with `why`."""

    state: rewording.State
    text: str = ""
    why: str = ""


class Hand(View):
    """Whose turn it is in a conversation (`model.hand`): `who` is `director`, `agent`, `queued`, `failed`, `idle` or `closed`; `since`
    its last fact (closing, end of the last run, message waiting, birth); `said` the last sentence it spoke when `who` is `director`."""

    who: Literal["director", "agent", "queued", "failed", "idle", "closed"]
    since: str
    said: str = ""


class AssignmentView(View):
    id: int
    key: str  # `assignment:<id>`: what a link follows and an owner names
    name: str
    label: str = ""  # what a person reads of it, its owner `assignment:<id>`'s label (its sessions'), else its name
    role: str  # the agent it plays, by its id
    role_name: str = ""  # that agent's name, what a person reads (its persona's, else its id)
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
    thread: str = ""  # what its owner gave it to hold, as it was born with it (`Birth.thread`)
    due: bool = False  # its current session, at rest, reached its threshold: it starts a new one, or is relieved, at its next run
    read_only: bool = False  # it was born read-only (`Birth.read_only`): what a brick above reads to hold its sessions off what writes

    outcome: str = ""  # how it was closed, `done` or `dropped`: only while it is archived (ADR 0092, D3)
    hand: Hand  # whose turn it is, worked out once (`model.hand`), the same in every read

    @computed_field  # type: ignore[prop-decorator]
    @property
    def working(self) -> bool:
        """Its current session, or a session below it at any depth, is in a run or has a message waiting: a relief now would archive a
        session whose run goes on. The one definition, read by whoever relieves."""
        c = self.current
        return c is not None and (c.live or c.tree_active > 0 or c.tree_pending > 0)

    @classmethod
    def of(
        cls, x: d.Listed, names: Mapping[str, str], current: SessionView | None, due: bool = False, role_name: str = ""
    ) -> AssignmentView:
        """`names`: the sessions' names, by id, for its requester; `current`: its current session, as Session picks it; `due`: whether
        its context reached its threshold, as the service reads it; `role_name`: its agent's name, from the agent's file."""
        a = x.entry
        assert a.id is not None
        c = current
        working = c is not None and (c.live or c.tree_active > 0 or c.tree_pending > 0)
        return cls(
            id=a.id,
            key=f"assignment:{a.id}",
            name=a.name,
            label=current.label if current is not None and current.label else a.name,
            role=a.role,
            role_name=role_name or a.role,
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
            thread=a.thread,
            due=due,
            read_only=a.read_only,
            outcome=a.outcome if x.archived else "",
            hand=Hand.model_validate(d.hand(archived=x.archived, current=current, working=working, born_at=a.born_at)._asdict()),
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


@dataclass(frozen=True)
class Reached:
    """An assignment an owner reaches (`Assignments.reach`): at `depth` 0 its own, below it a delegation. `parent` is the key of the
    assignment it was delegated by (empty at depth 0). Its sessions, archived ones too, from the newest to the oldest."""

    depth: int
    key: str
    name: str
    role: str
    archived: bool
    id: int
    born_at: str
    parent: str
    sessions: tuple[SessionState, ...]
    thread: str = ""  # what its owner gave it to hold at its birth (`steward`, `stage:<state>`, `task:<n>`, `talk`)

    @property
    def current(self) -> SessionState | None:
        """The session it plays on: the one not archived first, else the newest (`model.held`)."""
        return d.held(self.sessions, self.role)


@dataclass(frozen=True)
class Reach:
    """What works for an owner: the sessions given to it by hand (`direct`) and its assignments, at depth 0, then the delegations
    below them level by level (`model.reached_order`)."""

    direct: tuple[SessionState, ...] = ()
    assignments: tuple[Reached, ...] = ()

    @property
    def sessions(self) -> list[SessionState]:
        """The sessions of its own assignments, newest first."""
        return sorted((s for a in self.assignments if a.depth == 0 for s in a.sessions), key=lambda s: s.started_at, reverse=True)

    def assignment(self, role: str = "", *, name: str = "") -> Reached | None:
        """Its own assignment in `role`, of `name`, each when given: the one not archived first, then the newest."""
        mine = (a for a in self.assignments if a.depth == 0 and role in ("", a.role) and name in ("", a.name))
        found = sorted(mine, key=lambda a: a.archived)
        return found[0] if found else None

    def current(self, role: str = "", *, name: str = "") -> SessionState | None:
        """The current session of its own assignment in `role`, of `name`, each when given."""
        a = self.assignment(role, name=name)
        return a.current if a is not None else None

    def below(self) -> list[SessionState]:
        """The sessions of the delegations below its assignments, in their order: in no session's tree."""
        return [s for a in self.assignments if a.depth > 0 for s in a.sessions]


class AssignmentListing(View):
    assignments: list[AssignmentView]
    total: int


class AgentLink(View):
    """An agent another agent's view names: its id, what a link follows, and its name, its persona's or else its id."""

    id: str
    name: str


class AgentPersona(AgentLink):
    """An agent as a conversation shows it, read from the file of today: who speaks (`name`, as `identity.shown_names` says it), whether it has a face to
    fetch (`has_face`: the image itself is served by `Assignments.face`), its role and the description of it (`title`, `description`: empty when the file
    writes none)."""

    has_face: bool
    title: str = ""
    description: str = ""


class AgentOwn(View):
    """A path an agent keeps (`owns`, ADR 0068): its scope and path, and the mode the others stand to it by."""

    path: str
    mode: str


class Commit(View):
    """Where the commit of a file the Director wrote stands: `committed` (with its short id in `hash`) once the draft has recorded it, `written`
    while it has not; `committing` and `failed` (`why`) were the states of the Instance Steward's commit, which is gone. Read each time."""

    state: Literal["written", "committing", "committed", "failed"]
    hash: str = ""
    why: str = ""


class Instructions(View):
    """What the Director edits of an agent's file: the text of its `instructions`, and the fingerprint (sha256 of the whole file) that a write
    must give back, so that a file changed meanwhile is refused (`Assignments.edit`: CHANGED)."""

    text: str
    fingerprint: str
    commit: Commit


class AgentView(View):
    """A role as the instance reads it: the instance's declaration, completed by the brick above's (ADR 0032), and what the
    registry says of it. A field nobody writes is empty."""

    id: str
    declared_by: list[str]  # `instance` when its file declares it, none otherwise
    name: str = ""  # the name of its persona of the day
    persona: str = ""  # the word of the persona `cast.toml` gives it, '' when it has no line (the former block has no word)
    shown: str = ""  # what a person reads of it: its name, else its template's word, never its id (`Assignments.agent_names`)
    face: str = (
        ""  # a relative path in the instance's repository: the image the gateway serves (`Assignments.face`), its persona's of the day
    )
    personality: str = ""
    title: str = ""  # its short line, "" when it writes none: nothing is made up
    description: str = ""  # its few lines, "" when it writes none
    instructions: str = ""
    brief: str = ""  # what its session is told first, before the data of its birth
    harness: str = ""  # what its sessions run on (ADR 0090, D5); its file saying none is the default one (`Sessions.harnesses`)
    model: str = ""
    effort: str = ""
    skills: list[str] = []
    skills_missing: list[
        str
    ] = []  # those of `skills` the instance does not hold: neither its own nor pinned, left out of a session at launch
    mcp: list[str] | None = None  # its MCP servers by name; None: it names none, its sessions get the account's connectors (ADR 0097)
    mcp_problem: str = ""  # why `mcp.toml` defines nothing, when the agent names servers and the file is unreadable
    mcp_mode: str = "account"  # what its key makes of its connectors (`model.mode`)
    allowed_tools: list[str] = []
    disallowed_tools: list[str] = []
    error: str = ""  # why the instance's file does not read: the role is then shown bare
    department: str = ""
    owns: list[AgentOwn] = []  # the paths it keeps, alone to write them (ADR 0068)
    assignments: int = 0  # the assignments that have this role, archived ones too
    cost_usd: float = 0.0  # what all their sessions cost

    @classmethod
    def of(
        cls,
        id: str,
        instance: Agent | None,
        error: str,
        assignments: int,
        cost_usd: float,
        shown: str = "",
        skills_missing: Sequence[str] = (),
        mcp_problem: str = "",
        persona: Persona | None = None,
        cast: str = "",
        harness: str = "",
        unread: bool = False,
    ) -> AgentView:
        """The role `id` as the instance declares it (None: not declared there), played by `persona` (the day's, `cast` its word);
        `harness`: the one of an agent whose file names none."""
        r = instance or Agent(id)
        p = persona or Persona()
        return cls(
            id=id,
            declared_by=["instance"] if instance is not None else [],
            name=p.name,
            persona=cast,
            shown=shown,
            face=p.face or "",
            personality=p.personality or "",
            title=r.title or "",
            description=r.description or "",
            instructions=(r.instructions or "").strip(),
            brief=(r.brief or "").strip(),
            harness=r.harness or harness,
            model=r.model or "",
            effort=r.effort or "",
            skills=list(r.skills or ()),
            skills_missing=list(skills_missing),
            mcp=None if r.mcp is None else list(r.mcp),
            mcp_problem=mcp_problem if r.mcp is not None else "",
            mcp_mode=d.mode(r.mcp, unread),
            allowed_tools=list(r.allowed_tools or ()),
            disallowed_tools=list(r.disallowed_tools or ()),
            error=error,
            department=r.department or "",
            owns=[AgentOwn(path=o.path, mode=o.mode) for o in r.owns or ()],
            assignments=assignments,
            cost_usd=cost_usd,
        )


class DepartmentView(View):
    """A department and its agents' ids, by shown name then by id."""

    department: str  # empty: the agents that bear none
    agents: list[str]


class PlacePost(View):
    """A post an agent holds in a place: which, of which function (by its name), and the opaque ref of what holds its requests."""

    post: str
    function_name: str
    requests: str = ""


class PlaceHolding(View):
    """What an agent holds in a place: its posts there, or, with none, `recruit`: it is of the team the place's brick lists (ADR 0079), « Équipe »."""

    agent: str
    posts: list[PlacePost] = []
    recruit: bool = False


class Place(View):
    """A place of the organisation, the instance or one a brick above gives (`scope`, an opaque `<kind>:<ref>`, `scope_name`, what a person reads), with
    what each agent holds there, in the order the posts are given, the recruits after."""

    scope: str
    scope_name: str
    agents: list[PlaceHolding]

    @classmethod
    def places(cls, held: Sequence[AgentPost], recruited: Sequence[AgentRecruit], labels: Mapping[str, str]) -> list[Place]:
        """The places `held` and `recruited` name, each once, in the order the bricks above give them (the instance's first); `held`: the
        posts, each held by the agent it names; `labels`: each function's name."""
        found: dict[str, Place] = {}
        by: dict[tuple[str, str], PlaceHolding] = {}
        for p in held:
            place = found.setdefault(p.scope, cls(scope=p.scope, scope_name=p.scope_name, agents=[]))
            holding = by.get((p.scope, p.agent))
            if holding is None:
                holding = by[(p.scope, p.agent)] = PlaceHolding(agent=p.agent)
                place.agents.append(holding)
            holding.posts.append(PlacePost(post=p.post, function_name=labels.get(p.function, p.function), requests=p.requests))
        for r in recruited:
            place = found.setdefault(r.scope, cls(scope=r.scope, scope_name=r.scope_name, agents=[]))
            if (r.scope, r.agent) not in by:
                by[(r.scope, r.agent)] = holding = PlaceHolding(agent=r.agent, recruit=True)
                place.agents.append(holding)
        return list(found.values())


class AgentListing(View):
    """Every agent, by id, and the organisation they make (ADR 0042, D7; ADR 0091): the agents by department, and what each holds in each place."""

    agents: list[AgentView]
    departments: list[DepartmentView] = []  # by name, the agents without one last
    places: list[Place] = []  # the instance, then each of the others: what each agent holds there, a post or the team


class AgentAssignment(AssignmentView):
    """An assignment as its agent's page shows it: with the version of the agent it was born of."""

    version: int  # its `AgentVersion.number`


class AgentAssignments(View):
    """A page of an agent's assignments (`Assignments.agent_assignments`), newest first, and `total`, how many there are in all."""

    assignments: list[AgentAssignment]
    total: int


class DelegationPartner(View):
    """An agent an agent delegates to or receives delegations from, with how many each way."""

    agent: str
    agent_name: str
    given: int  # the delegations it gave this partner
    received: int  # the delegations it received from this partner


class AgentDelegations(View):
    """An agent's delegations by partner (`Assignments.delegations`), over the whole history, in one read: `given` and `received`, as
    `AgentCounts` says them, and `partners`, one line each whichever way they went, the most delegations first."""

    given: int
    received: int
    partners: list[DelegationPartner]


class AgentVersion(View):
    """A version of an agent (ADR 0042, D2): its instructions and its permissions when an assignment was born (`model.fingerprint`), with
    how many assignments were born of it and what they cost, always shown together (D9)."""

    number: int  # 1: the first it was born of
    fingerprint: str
    since: str  # when the first assignment of it was born
    declared: bool  # the agent as the instance declares it now: an assignment born now, that no brick above completes, is of it
    assignments: int
    cost_usd: float
    instructions: str = ""  # what its missions kept: no instructions is Claude Code as it is
    skills: list[str] = []
    allowed_tools: list[str] | None = None  # None: all the tools; the lists are sorted
    disallowed_tools: list[str] | None = None  # None: none that is never allowed

    @classmethod
    def of(cls, v: d.Numbered, declared: str) -> AgentVersion:
        """`declared`: the fingerprint of the agent as declared now, empty when nobody declares it or its file does not read."""
        return cls(
            number=v.number,
            fingerprint=v.fingerprint,
            since=v.since,
            declared=v.fingerprint == declared,
            assignments=v.assignments,
            cost_usd=v.cost_usd,
            instructions=v.words.get("instructions", ""),
            skills=v.words.get("skills") or [],
            allowed_tools=v.words.get("allowed_tools"),
            disallowed_tools=v.words.get("disallowed_tools"),
        )


class AgentPost(View):
    """A post an agent holds (ADR 0042, D3), as the brick above that gives it says it: who holds it (a reference: an agent's id, or the
    word of a template, which Agent reads as the agent it names, ADR 0076 D10; an agent's page says its id), where (`scope`, an opaque
    `<kind>:<ref>`, and `scope_name`, what a person reads), which post, of which function; `on_duty`: a relief of it held by this agent is not archived (a steward's post, ADR 0042 D5); `requests`: the opaque ref of what holds
    the requests made of the post (ADR 0051), empty when it has none."""

    agent: str
    scope: str
    scope_name: str
    post: str
    function: str
    on_duty: bool = False
    requests: str = ""


class AgentRecruit(View):
    """An agent a team lists that holds no post there (ADR 0079): who (a reference, as `AgentPost.agent`), and where (`scope`, an
    opaque `<kind>:<ref>`, and `scope_name`, what a person reads). What the Organisation says « Équipe » of; never a post."""

    agent: str
    scope: str
    scope_name: str


class OwnerWork(BaseModel):
    """What a brick above says of an owner's work, the work of its assignments: how it ended (`outcome`, a word of that brick, ""
    until it ended) and how many times the Director stepped in."""

    owner: str  # <kind>:<ref> of the brick above
    outcome: str = ""
    interventions: int = 0


class PostWork(BaseModel):
    """A post's work, as the brick above that gives it says it (ADR 0042, D9): where and which post (as `AgentPost` says it), and the owners whose assignments are the post's, the same work for each of them."""

    scope: str
    scope_name: str
    post: str
    function: str
    owners: list[OwnerWork] = []


class CostBin(View):
    """A bar of the histogram of what a session costs: from `low` to `high` (USD; `high` counts in the last bar only), `count` sessions."""

    low: float
    high: float
    count: int


class SessionCosts(View):
    """What a session of an agent costs, over the sessions of the window: their number, mean, median, p90 (USD) and the bars of their histogram."""

    count: int
    mean_usd: float
    median_usd: float
    p90_usd: float
    histogram: list[CostBin]
    usual: UsualRangeView

    @classmethod
    def of(cls, x: d.Distribution, usual: UsualRange) -> SessionCosts:
        return cls.model_validate(
            {
                "count": x.count,
                "mean_usd": x.mean_usd,
                "median_usd": x.median_usd,
                "p90_usd": x.p90_usd,
                "histogram": x.histogram,
                "usual": usual,
            }
        )


class CostDay(View):
    """A day of the series: the sessions that started that day (`YYYY-MM-DD`) and what they cost together (USD)."""

    day: str
    sessions: int
    cost_usd: float

    @classmethod
    def of(cls, x: d.Day) -> CostDay:
        return cls.model_validate(x)


class CostPoint(View):
    """A session of the window, as a point of the cost chart: its id (the key a page of the session opens by), when it started and what it
    cost (USD)."""

    session: str
    at: str
    cost_usd: float


class DelegatedCosts(View):
    """What the delegations given to one agent cost an agent (USD): how many, the cost of their trees together and on average, and the
    share (0 to 1) of what the agent cost in all."""

    agent: str
    agent_name: str
    count: int
    cost_usd: float
    mean_usd: float
    share: float

    @classmethod
    def of(cls, x: d.Delegated, names: Mapping[str, str]) -> DelegatedCosts:
        return cls(
            agent=x.agent, agent_name=names.get(x.agent, x.agent), count=x.count, cost_usd=x.cost_usd, mean_usd=x.mean_usd, share=x.share
        )


class RunPile(View):
    """A bar of the histogram of the runs it takes to solve a task: `count` assignments took `runs` runs."""

    runs: int
    count: int


class RunsToSolve(View):
    """How many runs it takes the agent to solve a task, the runs of a whole assignment from its first message to its end, over those
    resolved (`resolved`): their mean, median and a bar per number of runs; those that ended otherwise (`unresolved`) and those under
    way (`under_way`) are counted apart, never in the mean."""

    resolved: int
    mean: float
    median: float
    histogram: list[RunPile]
    unresolved: int
    under_way: int

    @classmethod
    def of(cls, x: d.Runs) -> RunsToSolve:
        return cls.model_validate(x)


class AgentCosts(View):
    """What an agent's sessions cost, as `Assignments.costs` answers it: the window it read (`since`, `until`: days; `since` empty when
    it began with the first session), the version it was filtered to (None: all), the distribution, the sessions one by one (`points`, the oldest first) and the series; then what the agent
    cost in all: its own sessions (`own_usd`) and its delegations (`delegated_usd`, by agent delegated to in `delegations`, each tree
    whole: what it delegated in its turn is in it); then how many runs its assignments take to be resolved (`runs`)."""

    agent: str
    version: int | None = None
    since: str
    until: str
    sessions: SessionCosts
    points: list[CostPoint]
    series: list[CostDay]
    own_usd: float
    delegated_usd: float
    delegations: list[DelegatedCosts]
    runs: RunsToSolve


class AgentCounts(View):
    """What the tabs of an agent's page count that the page does not carry, exact counts of the ledger: `given` and `received`."""

    missions: int = 0  # its assignments, archived ones too: `Assignments.agent_assignments(among="own")` pages them
    versions: int = 0
    given: int = 0  # the delegations its assignments own: `Assignments.agent_assignments(among="given")` pages them
    received: int = 0  # its assignments that are delegations (a part of its assignments): `among="received"`


class ConnectorLine(View):
    """One MCP server of an agent, as `model.connectors` judges it (ADR 0098, D10). `state`: `failed`, `undefined`, `unknown`, `connected`,
    `unread` (Vibe), or `undeclared` (a leak). `status`: what `init` said in the run that judged it (`needs-auth` among them). `ok`, `ko`:
    its calls over the window. The last run that said anything: its `session` (the key), `session_name` (what a person reads), `n` and `at`."""

    server: str
    state: str
    status: str = ""
    ok: int = 0
    ko: int = 0
    session: str = ""
    session_name: str = ""
    n: int = 0
    at: str = ""
    pending: str = ""  # `next` (named, not yet given to a run) or `gone` (dropped, its last run was given it)


class StrictKeep(View):
    """A server `mcp.toml` defines that a key would let the agent keep (`model.Keep`): its calls, whether it `called` it, its `absent` variables."""

    server: str
    ok: int = 0
    ko: int = 0
    called: bool = False
    absent: list[str] = []
    kept: bool = False  # named by the key the plan was drawn for


class StrictLoss(View):
    """A connector of the account that a key would take away (`model.Loss`): its calls, and whether it `to_define` in `mcp.toml`."""

    server: str
    ok: int = 0
    ko: int = 0
    to_define: bool = False


class StrictPlan(View):
    """What the passage to strict does to an agent without a key (`model.StrictPlan`): the `account`'s connectors its runs saw, what it
    `keeps`, what it `loses`, and how many of the account's it `never_called`."""

    account: int = 0
    keeps: list[StrictKeep] = []
    loses: list[StrictLoss] = []
    never_called: int = 0
    lost: int = 0  # of the account's, those the key takes away (`model.StrictPlan.lost`)
    used: int = 0  # of those lost, how many served in the window


class AgentConnectors(View):
    """The state of an agent's connectors: the servers it names (`declared`, None for none: its sessions get the account's) and its
    `harness`, which may read nothing of them (`unread`); `lines`, worst first; `leaks`, the servers its last strict run saw without being given them; `seen` servers and how many were
    `idle` (no key); `suggested`, the servers called, which a key `mcp` could name, and those of them that `to_define` in `mcp.toml`;
    `problems`, the failed, undefined and leaked; `unreadable`, why `mcp.toml` defines nothing; `strict`, what a key would keep and lose
    (None for an agent that has one, or whose harness reads nothing of them)."""

    declared: list[str] | None = None
    harness: str = ""
    unread: bool = False  # its harness reads nothing of the connectors
    lines: list[ConnectorLine] = []
    leaks: list[ConnectorLine] = []
    seen: int = 0
    idle: int = 0
    suggested: list[str] = []
    to_define: list[str] = []
    problems: int = 0
    unreadable: str = ""
    strict: StrictPlan | None = None
    detached: list[ConnectorLine] = []  # dropped from the key, still given to the last run
    attachable: list[str] = []  # the servers `mcp.toml` defines that the key does not name (`model.attachable`)
    mode: str = "account"  # what the key makes of them: `strict`, `none` (`mcp = []`), `account` or `unread` (`model.mode`)

    @classmethod
    def of(cls, c: d.Connectors, names: Mapping[str, str], plan: d.StrictPlan | None = None) -> AgentConnectors:
        """`c` shown, each line's session read by what a person reads of it (`names`, by session id; the id itself when unknown), with the
        `plan` of its passage to strict."""

        def line(x: d.Connector) -> ConnectorLine:
            return ConnectorLine.model_validate(x).model_copy(update={"session_name": names.get(x.session, x.session)})

        return cls.model_validate(c).model_copy(
            update={
                "lines": [line(x) for x in c.lines],
                "leaks": [line(x) for x in c.leaks],
                "detached": [line(x) for x in c.detached],
                "strict": None if plan is None else StrictPlan.model_validate(plan),
            }
        )


class ConnectorVariable(View):
    """A variable a server's definition names, and whether `.env.local` gives it a value. Its name only: the value never reaches a view."""

    name: str
    present: bool


class ConnectorUse(View):
    """One agent's use of a server (`model.Use`): its `agent` (the key) and `agent_name`, its `mode` (`strict`, `account`, `unread`), the
    `state` and `status` the rule judged, its calls and the last run that said anything (`session`, `session_name`, `n`, `at`)."""

    agent: str
    agent_name: str = ""
    mode: str
    state: str
    status: str = ""
    ok: int = 0
    ko: int = 0
    session: str = ""
    session_name: str = ""
    n: int = 0
    at: str = ""


class ConnectorEntry(View):
    """A server of the instance (`model.Entry`): its worst `state`, whether `mcp.toml` `defined` it, its `uses` by agent, its `variables`
    (by name), its calls and its last run."""

    server: str
    state: str
    defined: bool
    uses: list[ConnectorUse] = []
    variables: list[ConnectorVariable] = []
    ok: int = 0
    ko: int = 0
    session: str = ""
    session_name: str = ""
    n: int = 0
    at: str = ""
    fix: bool = False  # failed, undefined or lacking a variable (`model.needs_fix`)


class ConnectorSeen(View):
    """A connector the runs saw that the instance neither defines nor names (`model.Seen`): its `source` (`claude.ai` or `account`), its
    calls and the `agents` whose runs saw it."""

    server: str
    source: str
    ok: int = 0
    ko: int = 0
    agents: list[AgentLink] = []
    at: str = ""


class ConnectorTally(View):
    """How many servers are in a `state`."""

    state: str
    n: int


class ConnectorCatalogue(View):
    """The instance's connectors (`model.Catalogue`): `entries`, worst first; `seen`, those the runs saw and the instance does not hold;
    `to_fix`, the servers failed, undefined or lacking a variable, each counted once; `unreadable`, why `mcp.toml` defines nothing."""

    entries: list[ConnectorEntry] = []
    seen: list[ConnectorSeen] = []
    to_fix: int = 0
    unreadable: str = ""
    tally: list[ConnectorTally] = []  # the servers per state, worst first
    using: int = 0  # the distinct agents that use one
    absent: int = 0  # the variables `.env.local` does not give, over all the servers


class ConnectorDay(View):
    """The calls of a server on one day (`YYYY-MM-DD`), `ok` that worked and `ko` that failed."""

    day: str
    ok: int
    ko: int


class ConnectorTool(View):
    """A tool of a server, by its name without the prefix: its calls over the window, the agents that called it, and the start of the run of
    the last call."""

    tool: str
    ok: int
    ko: int
    agents: list[AgentLink] = []
    last: str = ""


class ConnectorUsage(View):
    """What the runs of the last 30 days called of a server: `days` (a day each, zeros too), `tools`, from the runs that kept the detail,
    `since`, the end of the first run that did (empty: none yet) and `before`, the calls `ok`/`ko` of the runs that kept none."""

    days: list[ConnectorDay] = []
    tools: list[ConnectorTool] = []
    since: str = ""
    before_ok: int = 0
    before_ko: int = 0


class ConnectorPage(View):
    """One server: its `entry` and its definition in `mcp.toml` (`command` and `args`, empty when it is not defined), `unreadable`, why the file defines nothing."""

    entry: ConnectorEntry
    command: str = ""
    args: list[str] = []
    unreadable: str = ""
    usage: ConnectorUsage = ConnectorUsage()


class ConnectorTrouble(View):
    """A connector that is a problem for some agents, for the instance's attention (ADR 0098): its `server`, its `status` (what
    `init` said: `failed`, `needs-auth`; `undefined`, `undeclared`), whether it is `remote` (a `url`: it is told apart by its login) and the
    `agents` it is a problem for, each a link."""

    server: str
    status: str
    remote: bool = False
    agents: list[AgentLink] = []


class ConnectorTroubles(View):
    """What the instance's attention says of the connectors, one list per kind of problem: `failed`, `undeclared`, `undefined`,
    `unrestricted` (the agents that still get the account's connectors), and `unreadable`, why `mcp.toml` defines nothing."""

    failed: list[ConnectorTrouble] = []
    undeclared: list[ConnectorTrouble] = []
    undefined: list[ConnectorTrouble] = []
    unrestricted: list[AgentLink] = []
    unreadable: str = ""


class AgentEdit(BaseModel):
    """What the Director changes of an agent, in one request (`Assignments.edit`): a field left out is not touched (read by
    `model_fields_set`), an empty one is « the default » and removes its key from the file."""

    harness: str | None = (
        None  # one of `Sessions.harnesses`; the default one, or "", removes the key; asking the one in place writes nothing
    )
    model: str | None = None
    effort: str | None = None
    title: str | None = None  # what it is shown by under its persona, and what it does: "" removes the key
    description: str | None = None
    persona: str | None = None  # the word of the persona that plays it (one line of `cast.toml`), "" for none
    instructions: str | None = None  # its instructions' text, written if the file is still the one `fingerprint` names
    fingerprint: str = ""  # the file's, as `Assignments.instructions` gave it: a file changed since is refused (CHANGED)
    message: str = ""  # the commit's message of the instructions; empty: `agent(<id>) : instructions`
    install: list[str] = []  # skills installed on it; one a library offers is pulled first
    uninstall: list[str] = []  # skills uninstalled from it
    connect: list[str] = []  # MCP servers attached to it (`mcp.toml` defines them); on an agent with no key, only with `strict`
    disconnect: list[str] = []  # MCP servers detached from it (they are in its key)
    strict: bool = False  # confirms the passage of an agent with no key to strict: its sessions no longer get the account's connectors
    account: bool = False  # removes its key `mcp`: its sessions get the account's connectors again (alone: no connect, no disconnect)


class AgentKey(View):
    """A key of an agent's file and its value: what a switch of harness would remove, or has removed."""

    key: str
    value: str


class AgentUnheld(View):
    """What a harness does not hold of what the agent's file declares: `kind` is `pattern`, `connector` or `relief` (`identity.Unheld`)."""

    kind: str
    name: str = ""


class AgentHarness(View):
    """A harness the agent may be switched to, for its page: `why` it cannot launch ("" when it can), what the switch would remove of its
    file (`drops`: the model and the effort it names) and what that harness does not hold of it (`unheld`). Both empty for the harness it
    is on."""

    harness: str
    why: str = ""
    drops: list[AgentKey] = []
    unheld: list[AgentUnheld] = []


class TunedHarness(View):
    """A harness an owner may tune to, as Session says it: `name` (what a person calls its CLI), whether it takes a `models` list (else its
    sessions keep the harness's own model and effort), `why` it cannot launch ("" when it can), whether it is the `default` one."""

    harness: str
    name: str = ""
    default: bool = False
    models: bool = True
    why: str = ""


class Tuned(View):
    """The tuning an owner of this agent would give (ADR 0115): the harness, the model and the effort retained, each with where it comes from
    (`asked`, `agent`, its file, `instance`, the instance's own, or `harness`, the harness's); the `harnesses` offered; what the retained
    harness does not hold of the agent's file (`unheld`) and what it clears of what was asked or written (`cleared`: a harness without models takes
    no model and no effort). Without a request, the defaults: what the form shows."""

    harness: str
    harness_from: str = "instance"
    model: str = ""
    model_from: str = "instance"
    effort: str = ""
    effort_from: str = "harness"
    harnesses: list[TunedHarness] = []
    unheld: list[AgentUnheld] = []
    cleared: list[AgentKey] = []
    agent_file: bool = False  # the agent has a file: its defaults are the agent's, else the instance's (what the form calls them)


class AgentSettings(View):
    """What an agent's sessions run on, and where each value comes from: `model_from` is `agent` (its file says it), `instance` (the
    instance's model, `DEBUSSY_MODEL`) or `harness` (the harness's own default: Vibe's); `effort_from` is `agent` or `harness`."""

    model: str = ""
    model_from: str = "instance"
    effort: str = ""
    effort_from: str = "harness"

    @classmethod
    def of(cls, agent: Agent | None, harness_model: str) -> AgentSettings:
        """The settings of `agent` (None: no file, its defaults), `harness_model` being what its harness gives when the file names no model
        (`Session.harnesses`: the instance's, or "" for a harness with models of its own). Pure."""
        r = agent or Agent("")
        return cls(
            model=r.model or harness_model,
            model_from="agent" if r.model else ("instance" if harness_model else "harness"),
            effort=r.effort or "",
            effort_from="agent" if r.effort else "harness",
        )


class AgentEdited(View):
    """What an edit answers: the agent as `agents` lists it, the keys it removed (`dropped`: the model and the effort a switch of harness
    took away, as the file had them), its instructions when it wrote them (their new fingerprint, their commit), and its skills when it
    installed or uninstalled some, with why those just installed cannot be called (`uncallable`: announced, never refused)."""

    agent: AgentView
    dropped: list[AgentKey] = []
    instructions: Instructions | None = None
    skills: list[str] | None = None  # the skills installed on it after the edit, in its file's order
    uncallable: dict[str, Literal["no_tool", "human_only"]] = {}


class AgentDetail(View):
    """One agent: its identity as the instance declares it and its versions, newest first; its assignments are paged apart
    (`Assignments.agent_assignments`), `counts` says how many each tab holds. An agent nobody declares (`agent.declared_by` empty: its file is gone, or a brick above alone declares it) is read by its
    assignments."""

    agent: AgentView
    posts: list[AgentPost] = []  # where it holds a post, as the bricks above give them
    versions: list[AgentVersion] = []
    counts: AgentCounts = AgentCounts()  # what its tabs count that this page does not carry
    # the Director's conversations with it, newest first, each at its place: its `owner` (the instance's, ADR 0050, or a brick above's, ADR 0079)
    conversations: list[AssignmentView] = []
    conversation: AssignmentView | None = None  # the one a message reaches by default: the newest not archived
    places: dict[
        str, str
    ] = {}  # what the owners of the conversations held elsewhere than the instance are called, by owner (an unknown one is left out)
    discussions: list[AssignmentView] = []  # the Director's threads with the instance's steward about it, newest first
    discussion: AssignmentView | None = None  # the one a message reaches by default: the newest not archived
    file: str = ""  # its file in the instance's `agents/`, as written; empty when the instance writes none
    connectors: AgentConnectors = AgentConnectors()  # the state of its MCP servers, from what its ended runs said of them (ADR 0098)
    harnesses: list[AgentHarness] = []  # each harness it may run on: why it cannot launch, what a switch to it drops and it does not hold
    settings: AgentSettings = AgentSettings()  # the model and the effort its sessions run on, each with where it comes from


class NewAgent(BaseModel):
    """What the Director asks for a new agent: its name, which is the persona's. Its id is not asked: the system emits it (ADR 0076)."""

    name: str


class PersonaView(View):
    """A persona of the instance (`personas/<word>.toml`, ADR 0096): its `word` (its identity), name, face and personality, and the agent
    that plays it (`agent`, its id, and `agent_name`, what a person reads; both empty for a free persona). `state` says where it comes from:
    `own`, `pulled` (with its `source`, `version` and `update`, as an avatar's) or, offered by a library, `offered` (T5)."""

    word: str
    name: str
    face: str = ""
    personality: str = ""
    agent: str = ""
    agent_name: str = ""
    state: str = "own"  # `own`, `pulled` from a library (its line `[[persona]]`) or `offered` by one, not pulled yet
    source: str = ""
    version: str = ""  # the short id of the version a pulled persona is at
    update: str = ""  # the short id of the version its source holds when the file differs there


class NewPersona(BaseModel):
    """What the Director writes of a persona: a name, a face (a relative path of the instance's repository) and a personality."""

    name: str
    face: str = ""
    personality: str = ""


class AgentCreated(View):
    """An agent born: `id`, the one the system emitted for it (what every command asks for), and its `name`."""

    id: str
    name: str


class AgentMerge(View):
    """An agent merged into another (`Assignments.merge`): `source` and `into`, each with its name; the ids of the `assignments`
    that took the role of `into`, how many `sessions` went with them; the open assignments of a brick above
    (those with no thread) that moved as they were (`open`); the threads put aside before (`retired`); whether the source's file was
    deleted; and whether it was `applied`."""

    source: str
    source_name: str
    into: str
    into_name: str
    assignments: list[int]
    sessions: int
    retired: list[AssignmentView]
    open: list[AssignmentView]
    file_deleted: bool
    applied: bool


class TemplateView(View):
    """An agent template the package carries (ADR 0032, D6 bis), and whether the instance has pulled it: `to_pull` (no file of that
    id) or `pulled` (a file of that id: it is the agent's, the template is only what it was copied from)."""

    id: str
    state: Literal["to_pull", "pulled"]
    agent: str = ""  # the agent that comes from it, by its id (ADR 0076): empty while none does
    source: str = ""  # the library it is offered by (ADR 0088); empty: the package's
    update: str = (
        ""  # the short id of the version its source holds when its file differs there from the one pulled (information only, ADR 0088, D4)
    )


class Citation(View):
    """A command a file of the instance's agents cites: `command` as written, `words` (`thing show`) and `options` (`--id`), and `wrong`, why
    the CLI lacks it (or that no list of its commands is known yet)."""

    agent: str
    command: str
    words: list[str]
    options: list[str]
    wrong: str = ""  # why this CLI lacks it (a word that is no command, an option it does not take); empty when it has it


class SkillNeed(View):
    """A skill an agent installs, as the catalogue stands to it (ADR 0088): `here` (the instance's, or pinned already), `to_pin` (a plugged
    source offers it: `source` and `version`, the short id of its copy's commit, say what a pull would pin), `to_plug` (none offers it, and the agent
    names `sources` to plug, one of which the Director may) or `unknown` (none offers it, nothing to plug)."""

    name: str
    state: str  # here | to_pin | to_plug | unknown
    source: str = ""
    version: str = ""
    sources: list[str] = []  # for `to_plug`: the sources the agent says to look in, one button each


class AgentPreview(View):
    """What the Director reads before a template of a source is pulled (ADR 0088): the file whole (`text`, which a pull writes as it is),
    then what it grants and asks: the tools allowed and refused, the paths it keeps (`owns`), its model and effort, its skills (`skills_needed`:
    each as the catalogue stands to it, a `SkillNeed`), the `debussy` commands it cites, and its face, with `face_missing` when the instance has no such
    image and, when a library offers it, `face_offer`, the avatar to pull (the face is never pulled with the agent)."""

    word: str
    source: str
    version: str  # the short id of the commit the file is read at
    text: str
    allowed_tools: list[str] = []
    disallowed_tools: list[str] = []
    owns: list[str] = []
    model: str = ""
    effort: str = ""
    skills: list[str] = []
    skills_needed: list[SkillNeed] = []
    commands: list[Citation] = []
    face: str = ""
    face_missing: bool = False
    face_offer: str = ""  # the name of the avatar a library offers for a face the instance lacks; empty otherwise


class AgentAnswer(View):
    """What the instance answers for an agent a word names (ADR 0093, D5 c): `here` (an agent of its own serves the word), `generic` (the
    word of a template of the package, no agent from it), `to_pull` (a source offers it: `source`, `version`, and `grants`, what it grants,
    read there), `two` (two agents come from the word, `why` says which) or `unknown` (`why` says no source offers it, or its file does
    not read)."""

    word: str
    state: str  # here | generic | to_pull | two | unknown
    source: str = ""
    version: str = ""
    grants: AgentPreview | None = None
    why: str = ""


class FaceAnswer(View):
    """What the instance answers for the face an agent to pull wears: `here` (it holds the image), `to_pull` (a source offers it in
    `avatars/`: `source`) or `unknown`; `name` is the image's file."""

    name: str
    state: str  # here | to_pull | unknown
    source: str = ""


class Answers(View):
    """What the instance has of the words asked (`Assignments.answers`): `agents`, one each in the order asked; `skills`, each skill asked
    and each an agent to pull brings, once, as the catalogue stands to it (`SkillNeed`, with the sources to plug when none offers it);
    `faces`, that of each agent to pull that wears one."""

    agents: list[AgentAnswer] = []
    skills: list[SkillNeed] = []
    faces: list[FaceAnswer] = []


class Unfilled(View):
    """An agent that holds posts and has no file in the instance, and has a template of its id to pull: `posts` are the posts it
    holds, as a person reads them."""

    agent: str
    posts: list[str]


class Miscast(View):
    """What is wrong in the instance's cast (`cast.toml`, ADR 0096), in the words of the personas, never an id: `orphans`, the personas whose
    line names an agent that is gone; `unknown`, the words of a line that have no file; `doubles`, the personas two agents hold; `unreadable`,
    why a file does not read (`cast.toml` or a persona's), empty when all read."""

    orphans: list[str] = []
    unknown: list[str] = []
    doubles: list[str] = []
    unreadable: str = ""

    @property
    def empty(self) -> bool:
        return not (self.orphans or self.unknown or self.doubles or self.unreadable)


class SkillSource(View):
    """A library of skills the instance plugs in (`library.toml`): where it is read from, the version it is at (the short id of its
    commit; empty when it is not copied on this machine) and its funnel: `available`, the skills its copy holds (None when `problem`
    says why it gives nothing: a folder, no longer a library, ADR 0077, or a copy not made yet); `pulled`, the skills pinned from it,
    those made the instance's own included; `adopted`, those of them installed on at least one agent; `used`, those a session called at least once (None when this answer did not read
    the sessions: `Assignments.library_usage` does)."""

    source: str
    available: int | None
    pulled: int
    adopted: int
    commit: str
    path: str
    problem: str = ""
    used: int | None = None
    offers: dict[str, int] = {}  # what its copy offers, by kind (`skill`, `avatar`, `agent`, ...: those declared, ADR 0088, ADR 0093)


class AvatarView(View):
    """An avatar of a source's `avatars/` (state `offered`) or pulled into the instance's (`pulled`): its file's name, the source, the version
    it was pulled at (short; empty while offered), and `update`, the short id of the version its source holds when the image differs there
    (empty: it does not, or the source cannot say). `collection` is the sub-folder of `avatars/` it sits in at its source, empty outside any
    (ADR 0088 D1, amended)."""

    name: str
    source: str
    state: str
    version: str = ""
    update: str = ""
    collection: str = ""


class LibrarySkill(View):
    """A skill of the instance's catalogue (ADR 0077): `own`, in its `skills/` folder (written there, or made its own: `origin` says from
    where); `pulled`, pinned in `library.toml` at `version`; or `library`, offered by a library it has not pulled. `source` is the library
    (`skills/` for one of the instance's own), `path` its folder there; `update`, the short id of a newer version of that folder in the
    library's copy (for one made its own: the library moved since); `folder`, the folder that holds it, relative to the root of its library
    (`skills/` for an own one; a library limited to a folder, ADR 0077 D6, from that folder), in posix, `""` at the root; `agents`, those
    that install it."""

    name: str
    description: str
    source: str
    path: str = ""
    folder: str = ""
    state: Literal["own", "pulled", "library"] = "library"
    version: str = ""
    update: str = ""
    origin: str = ""
    agents: list[str] = []
    installed: bool = False  # on the agent the catalogue was read for


class SkillDetail(View):
    """A skill to read: its line of the catalogue, its `SKILL.md`, the other files of its folder (relative paths), and `diff`, the lines
    of what its update changes (for one made its own: what its library changed since), empty when there is none."""

    skill: LibrarySkill
    text: str
    files: list[str]
    diff: list[str] = []


class SkillUsage(View):
    """What an agent did with a skill, over all its sessions: `calls` (0 and `never_used` for one installed and never called), the start of
    the run of its last call, whether it is installed on the agent now, and whether a library still holds it.
    `uncallable`: why a session of the agent cannot call it (`no_tool`: no `Skill` tool; `human_only`: its `SKILL.md` says `disable-model-invocation`), read from the agent's file and the skill's of today; empty when it can
    or when nothing reads."""

    name: str
    installed: bool
    in_catalogue: bool
    calls: int
    last_used: str
    never_used: bool
    uncallable: Literal["", "no_tool", "human_only"] = ""
