"""views: what crosses the Agent brick's interface. The requests (`Birth`, `AgentTell`) are validated once here; the answers are
`View`s, read from the brick's dataclasses by attribute. An agent's sessions are Session's own views, as Session answers them."""

from __future__ import annotations

from collections.abc import Mapping

from pydantic import BaseModel, field_validator

from debussy.agent import model as d
from debussy.kernel.caller import key, shown
from debussy.kernel.text import checked_title
from debussy.kernel.views import View
from debussy.session import Effort, SessionView


class Birth(BaseModel):
    """What an agent is born with: its role, its owner, what its sessions are started with, and its brief, what its first session is
    told before the first message (its instructions, what it works for)."""

    role: str
    owner: str = "director"  # director | agent:<id> | <kind>:<ref> of a brick above
    title: str = ""
    model: str = ""  # empty: the instance's default model
    effort: Effort = ""
    cwd: str = ""
    brief: str = ""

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


class AgentTell(BaseModel):
    """A message to an agent: by its name (or `agent:<id>`), and with `birth`, born first if there is none of that name. Without a
    name, a birth makes a new agent, named by the brick. The text may be empty when the agent's brief says it all."""

    name: str = ""
    text: str = ""
    birth: Birth | None = None


class AgentView(View):
    id: int
    key: str  # `agent:<id>`: what a link follows and an owner names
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
    def of(cls, x: d.Listed, names: Mapping[str, str], current: SessionView | None) -> AgentView:
        """`names`: the sessions' names, by id, for its requester; `current`: its current session, as Session picks it."""
        a = x.entry
        assert a.id is not None
        return cls(
            id=a.id,
            key=f"agent:{a.id}",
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


class AgentDetail(View):
    agent: AgentView
    sessions: list[SessionView] = []  # all its sessions, newest first


class Owned(View):
    """What an owner has through its agents: its agents, archived ones too, and all their sessions, newest first."""

    agents: list[AgentView] = []
    sessions: list[SessionView] = []

    def agent(self, role: str) -> AgentView | None:
        """Its agent in `role`: the one not archived first, then the newest."""
        found = sorted((a for a in self.agents if a.role == role), key=lambda a: a.archived)
        return found[0] if found else None

    def current(self, role: str) -> SessionView | None:
        """The current session of its agent in `role`."""
        a = self.agent(role)
        return a.current if a is not None else None


class AgentListing(View):
    agents: list[AgentView]
    total: int
