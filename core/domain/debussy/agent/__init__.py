"""agent: the Agent brick. An agent is a role held for an owner, played by sessions (ADR 0025): the bricks above give it its role
and its owner (an orchestrator, a master, the instance's master and its sub-agents). Its sessions are owned by `agent:<id>`, the one kind of owner it gives Session; its
current session, the newest not archived, hears what is said to it and bears its name. It stands on Session and names no brick above it:
its owner is an opaque `<kind>:<ref>` it keeps and never reads, as Session does (ADR 0016).

Its interface is this package, and nothing else may be imported from outside the brick:

    from debussy.agent import Agents, AgentTell, Birth
    agents.tell(AgentTell(name="lead-7", text="go", birth=Birth(role="lead", owner="ticket:7", brief="…")), caller)   # born, then told
    agents.tell(AgentTell(name="lead-7", text="et ensuite ?"), caller)          # told through its current session
    agents.birth("keeper", Birth(role="keeper", owner="ticket:7"), caller)       # an agent that owns before it speaks: no session yet
    agents.get("lead-7"); agents.get("agent:3")      # the agent, its current session, all its sessions
    agents.list(owner="ticket:7", role="lead")       # the agents not archived, newest first
    agents.owned("ticket:7").current("lead")        # what an owner has through its agents; the current session of the one in a role

    wire(ledger, sessions)    the brick on the ledger, starting its sessions through Session
    SCHEMA_V1                 its table, an entry of the one ledger's migrations (`debussy.schema`), and the adoption of what was there

Behind it, the brick's own files: model.py (the words and the rules, pure), store.py (its table), service.py (`Agents`), views.py
(what crosses the interface). Refusals are `kernel.errors.DomainError`s."""

from __future__ import annotations

from debussy.agent.service import Agents
from debussy.agent.store import SCHEMA_V1
from debussy.agent.views import AgentDetail, AgentListing, AgentTell, AgentView, Birth, Owned
from debussy.kernel.sqlite import Ledger
from debussy.session import Sessions


def wire(ledger: Ledger, sessions: Sessions) -> Agents:
    """The brick on the ledger, its sessions run by Session."""
    return Agents(ledger, sessions)


__all__ = ["SCHEMA_V1", "AgentDetail", "AgentListing", "AgentTell", "AgentView", "Agents", "Birth", "Owned", "wire"]
