"""connections: `Connections`, the MCP servers of the instance as its agents use them (ADR 0098), what `Assignments.connectors` is: the servers
`mcp.toml` defines (`connectors.py`), set against what the agents' files name and what the runs of the last 30 days saw. The rules are
`model.connectors`, `model.catalogue`, `model.troubles` and `model.strict_plan`. No value of a variable is ever shown, its name alone.

    catalogue()             each server with its worst state, its uses by agent, its variables, and what the runs saw of the others
    page(name)              one of them with its definition and its calls, day by day and tool by tool
    server(name)            its definition alone (None: none, or the file does not read)
    troubles()              what is wrong with them, a line a kind: what the instance's attention says
    strict_plan(id, keep)   what an agent keeps and loses when its file names its servers

It takes no lock: it reads files, and asks Session, which takes its own. What the runs saw is asked once for all the agents of an answer."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence

from debussy.agent import model as d
from debussy.agent.connectors import Connectors
from debussy.agent.declarations import Declarations, Organisation, Personas
from debussy.agent.harnesses import Harnesses
from debussy.agent.identity import Agent
from debussy.agent.views import (
    AgentConnectors,
    AgentLink,
    ConnectorCatalogue,
    ConnectorDay,
    ConnectorEntry,
    ConnectorPage,
    ConnectorSeen,
    ConnectorTally,
    ConnectorTool,
    ConnectorTrouble,
    ConnectorTroubles,
    ConnectorUsage,
    ConnectorUse,
    ConnectorVariable,
    StrictPlan,
)
from debussy.kernel.errors import invalid, not_found
from debussy.session import McpServer, ServerSeen, ServerUsage, Sessions

CONNECTOR_NAME = re.compile(
    r"[A-Za-z0-9_-]{1,64}"
)  # a server's name as a view asks it: a defined one, or a key the runs saw (`claude_ai_Gmail`)


class Connections:
    def __init__(self, mcp: Connectors, sessions: Sessions, declarations: Declarations, harnesses: Harnesses):
        """`mcp`: the servers the instance defines, and which of their variables `.env.local` gives; `sessions`: what the runs saw and called of
        them; `declarations`: the agents and the servers their files name; `harnesses`: whether the one an agent runs on holds any."""
        self._mcp, self._sessions, self._declarations, self._harnesses = mcp, sessions, declarations, harnesses

    def catalogue(self) -> ConnectorCatalogue:
        """The instance's connectors (`model.catalogue`): each server's worst state, its uses by agent, its variables by name (present or
        not, never a value) and what the runs saw of the others. A read of the ledger, of `mcp.toml`'s `stat` and of `.env.local`'s."""
        known = self._declarations.organisation(set())
        defined, unreadable, states = self._states(known)
        found = d.catalogue(states, set(defined), unreadable)
        return self._catalogue_view(found, defined)

    def page(self, name: str) -> ConnectorPage:
        """One server of `catalogue()` with its definition: NOT_FOUND `NO_SERVER` for a name neither defined, nor named, nor seen; INVALID
        `SERVER` for a name that cannot be one."""
        if not CONNECTOR_NAME.fullmatch(name):
            raise invalid("SERVER", f"Un nom de serveur tient en lettres, chiffres, _ et -, 64 caractères au plus : {name!r}.")
        known = self._declarations.organisation(set())
        defined, unreadable, states = self._states(known)
        found = d.catalogue(states, set(defined), unreadable)
        view = self._catalogue_view(found, defined)
        entry = next((e for e in view.entries if e.server == name), None)
        if entry is None:
            if not any(x.server == name for x in view.seen):
                raise not_found("NO_SERVER", f"Aucun serveur « {name} » : ni défini, ni nommé par un agent, ni vu dans les runs.")
            entry = ConnectorEntry(server=name, state="unknown", defined=False)
        server = defined.get(name)
        usage = self._connector_usage(name)
        # one count for the page: the head says what the bars add up to (every run that called the server, by its day), while the rows
        # by agent keep each agent's own, by the mode of its key
        entry = entry.model_copy(update={"ok": sum(x.ok for x in usage.days), "ko": sum(x.ko for x in usage.days)})
        return ConnectorPage(
            entry=entry,
            command=server.command if server else "",
            args=list(server.args) if server else [],
            url=server.url if server else "",
            transport=server.transport if server and server.url else "",
            headers=dict(server.headers) if server else {},
            unreadable=unreadable,
            usage=usage,
        )

    def server(self, name: str) -> McpServer | None:
        """The server `mcp.toml` defines under `name` (None: none, or the file does not read): what the account's login declares."""
        return self._mcp.read()[0].get(name)

    def troubles(self) -> ConnectorTroubles:
        """What is wrong with the connectors of the instance's agents, `model.troubles` of the catalogue:
        what the instance's attention says, one line a kind. A read of the ledger and of `mcp.toml`'s `stat`, the lock released for the file."""
        known = self._declarations.organisation(set())
        defined, unreadable, states = self._states(known)
        found = d.troubles(d.catalogue(states, set(defined), unreadable))

        def links(ids: Iterable[str]) -> list[AgentLink]:
            return [self._link(i, known.names, known.personas) for i in ids]

        kinds = {n: s.kind for n, s in defined.items()}

        def shown(ts: list[d.Trouble]) -> list[ConnectorTrouble]:
            return [
                ConnectorTrouble(
                    server=t.server,
                    status=t.status,
                    kind=kinds.get(t.server, ""),
                    connectable=d.can_connect(kinds.get(t.server, ""), t.status),
                    agents=links(t.agents),
                )
                for t in ts
            ]

        return ConnectorTroubles(
            failed=shown(found.failed),
            undeclared=shown(found.undeclared),
            undefined=shown(found.undefined),
            unrestricted=links(found.unrestricted),
            unreadable=found.unreadable,
        )

    def strict_plan(self, id: str, keep: Sequence[str]) -> StrictPlan | None:
        """What the passage to strict of `id` does with a key naming `keep`: its servers kept and the account's connectors it loses,
        with their calls. None for an agent that has a key, or whose harness reads nothing of the connectors. A read of the ledger and of `mcp.toml`'s `stat`."""
        d.checked_agent(id)
        known = self._declarations.organisation({id})
        mine, error = known.declared[id]
        seen = self._sessions.servers_seen([id])[id]
        defined, _ = self._mcp.read()
        found = self._state_of(mine if not error else None, defined, known.mcp_problem, seen)
        plan = self._plan(found, defined, keep)
        return None if plan is None else StrictPlan.model_validate(plan)

    def _of(self, id: str, mine: Agent | None, error: str, unreadable: str) -> AgentConnectors:
        """The state of `id`'s connectors (`model.connectors`): what Session kept of its runs, the servers `mcp.toml` defines now, and the
        plan of its passage to strict for the servers it called (the variables `.env.local` gives, by name). A read of the ledger and of
        the stat of `mcp.toml` and `.env.local`, the lock released for the files."""
        seen = self._sessions.servers_seen([id])[id]
        names = self._sessions.names({x.session for x in seen})
        defined, _ = self._mcp.read()
        declared = mine.mcp if mine is not None and not error else None
        found = self._state_of(mine if not error else None, defined, unreadable, seen)
        plan = self._plan(found, defined, [n for n in found.suggested if n in defined])
        return AgentConnectors.of(found, names, plan).model_copy(update={"attachable": d.attachable(declared, set(defined))})

    def _states(self, known: Organisation) -> tuple[dict[str, McpServer], str, dict[str, d.Connectors]]:
        """The servers `mcp.toml` defines, why it is unreadable, and `model.connectors` of each agent `known` declares, by id."""
        defined, unreadable = self._mcp.read()
        states = {}
        read = {id: mine for id, (mine, error) in known.declared.items() if mine is not None and not error}
        seen = self._sessions.servers_seen(read)  # one read for every agent, not one each
        for id, mine in read.items():
            states[id] = self._state_of(mine, defined, unreadable, seen[id])
        return defined, unreadable, states

    def _state_of(self, mine: Agent | None, defined: Mapping[str, McpServer], unreadable: str, seen: Sequence[ServerSeen]) -> d.Connectors:
        """`model.connectors` of an agent as it is declared (`mine`: None when it is not, or does not read), on its harness."""
        on = self._harnesses.on(mine)
        return d.connectors(mine.mcp if mine is not None else None, set(defined), unreadable, on.harness, seen, "connector" in on.unheld)

    def _plan(self, found: d.Connectors, defined: Mapping[str, McpServer], keep: Sequence[str]) -> d.StrictPlan | None:
        """`model.strict_plan` of `found` for a key naming `keep`, with the variables `.env.local` gives."""
        return d.strict_plan(
            found, {n: s.env for n, s in defined.items()}, self._mcp.present({v for s in defined.values() for v in s.env}), keep
        )

    def _connector_usage(self, name: str) -> ConnectorUsage:
        """What the runs of the last 30 days called of the server `name`, Session's `server_usage` with the roles that called each tool as links."""
        got: ServerUsage = self._sessions.server_usage(name)
        names = self._declarations.names({r for t in got.tools for r in t.roles})
        personas = self._declarations.today()
        return ConnectorUsage(
            days=[ConnectorDay(day=x.day, ok=x.ok, ko=x.ko) for x in got.days],
            tools=[
                ConnectorTool(tool=t.tool, ok=t.ok, ko=t.ko, agents=[self._link(r, names, personas) for r in t.roles], last=t.last)
                for t in got.tools
            ],
            since=got.since,
            before_ok=got.before.ok,
            before_ko=got.before.ko,
        )

    def _catalogue_view(self, found: d.Catalogue, defined: Mapping[str, McpServer]) -> ConnectorCatalogue:
        """`found` shown: agents and sessions by name, each defined server's variables checked against `.env.local` by name."""
        present = self._mcp.present({n for s in defined.values() for n in s.env})
        sessions = {u.session for e in found.entries for u in e.uses if u.session} | {e.session for e in found.entries if e.session}
        session_names = self._sessions.names(sessions)
        agents = self._declarations.names({u.agent for e in found.entries for u in e.uses} | {a for s in found.seen for a in s.agents})
        personas = self._declarations.today()
        absent: dict[str, list[str]] = {}
        entries = []
        for e in found.entries:
            env = defined[e.server].env if e.server in defined else ()
            variables = d.variables(env, present)
            absent[e.server] = [v.name for v in variables if not v.present]
            uses = [
                ConnectorUse.model_validate(u).model_copy(
                    update={"agent_name": agents.get(u.agent, u.agent), "session_name": session_names.get(u.session, u.session)}
                )
                for u in e.uses
            ]
            entries.append(
                ConnectorEntry.model_validate(e).model_copy(
                    update={
                        "uses": uses,
                        "variables": [ConnectorVariable.model_validate(v) for v in variables],
                        "session_name": session_names.get(e.session, e.session),
                        "fix": d.needs_fix(e.state, absent[e.server]),
                        "kind": (kind := defined[e.server].kind if e.server in defined else ""),
                        "connectable": any(d.can_connect(kind, u.status) for u in uses),
                    }
                )
            )
        seen = [
            ConnectorSeen(
                server=x.server,
                source=x.source,
                ok=x.ok,
                ko=x.ko,
                agents=[self._link(a, agents, personas) for a in x.agents],
                at=x.at,
                failed=x.failed,
            )
            for x in found.seen
        ]
        return ConnectorCatalogue(
            entries=entries,
            seen=seen,
            to_fix=d.to_fix(found.entries, absent),
            unreadable=found.unreadable,
            tally=[ConnectorTally(state=s, n=n) for s, n in d.tally(found.entries)],
            using=d.agents_using(found.entries),
            absent=sum(len(v) for v in absent.values()),
        )

    @staticmethod
    def _link(id: str, names: Mapping[str, str], personas: Personas) -> AgentLink:
        """The agent `id` as another agent's view names it: its name (its id when it has none) and what its file writes of its role."""
        return AgentLink(id=id, name=names.get(id, id), title=personas.titles.get(id, ""), description=personas.descriptions.get(id, ""))
