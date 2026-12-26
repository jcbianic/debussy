"""trace: `AgentTrace`, what an agent leaves by working, over its whole history (ADR 0116), what `Assignments.trace` is: its assignments, the
delegations below them, what their sessions cost, what became of its skills, and what a learning reads of it all.

    assignments(id, among, limit, offset, partner, version)   a page of its assignments, of the delegations they gave or of those it received
    delegations(id)                       the agents it gave to and received from, counted each way
    costs(id, since, until, version)      what a session of it costs, its days, its delegations beside it, how many runs a task takes it
    skill_usage(id)                       what it did with each of its skills
    calls(day)                            what the runs of a UTC day called, all agents, each under its own
    learning_brief(id, req)               what a learning of it is told: its file now and the assignments chosen (ADR 0042, D8)

Each that takes an id refuses one that is none and, but for `skill_usage`, an agent nobody knows. The ledger is read under its lock, which is released before a file, a session's stream
or a brick above is."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

from debussy.agent import learning
from debussy.agent import model as d
from debussy.agent import skills as words
from debussy.agent.declarations import Declarations
from debussy.agent.identity import Agent
from debussy.agent.installed import Installed
from debussy.agent.reading import Reading
from debussy.agent.store import AssignmentStore
from debussy.agent.views import (
    AgentAssignment,
    AgentAssignments,
    AgentCalls,
    AgentCosts,
    AgentDelegations,
    CostDay,
    CostPoint,
    DelegatedCosts,
    DelegationPartner,
    Learning,
    Player,
    PostWork,
    RunsToSolve,
    SessionCosts,
    SkillUsage,
)
from debussy.kernel.caller import key
from debussy.kernel.errors import invalid, not_found, refused
from debussy.kernel.usual import usual_range
from debussy.library import Upstream
from debussy.session import Sessions


class AgentTrace:
    def __init__(
        self,
        store: AssignmentStore,
        lock: Any,
        sessions: Sessions,
        declarations: Declarations,
        reading: Reading,
        skills: Installed,
        upstream: Upstream,
        *,
        players: Callable[[Iterable[str]], Mapping[str, Player]],
        works: Callable[..., Sequence[PostWork]],
        clock: Callable[[], str],
    ):
        """`lock`: the ledger's; `skills`: those installed on the agent, `upstream`: those the instance could install; `players`: who plays
        each of these sessions (`Chains.players`); `works`: the work of the posts
        an agent holds, as a brick above says it (never asked under the lock)."""
        self._store, self._lock, self._sessions, self._declarations, self._reading = store, lock, sessions, declarations, reading
        self._skills, self._upstream, self._works, self._clock = skills, upstream, works, clock
        self._players = players

    def assignments(
        self, id: str, among: str = "own", limit: int = 50, offset: int = 0, partner: str = "", version: int | None = None
    ) -> AgentAssignments:
        """A page of the assignments of the agent `id`, newest first, with `total`, how many there are: `among` says which, `own` the ones
        that play it, `given` the delegations those own (whatever their agent, their `version` 0: it is another agent's), `received` its own
        that are delegations. Each with its current session and the version of the agent it was born of, numbered as `Assignments.agent` numbers them
        (`model.numbering`, from a grouping in SQL, no assignment loaded for it). `partner` narrows `given` to the delegations given to that
        agent and `received` to those received from it (a well-formed agent with none gives an empty page). INVALID `AMONG`, `PAGE`, `AGENT`
        (a malformed partner), `PARTNER` (one among `own`), `VERSION` for a version it never had; NOT_FOUND for an agent nobody declares, plays or gives a post. Files are read
        with the lock released."""
        d.checked_agent(id)
        if among not in ("own", "given", "received"):
            raise invalid("AMONG", f"quelles affectations ? own, given ou received, pas {among!r}")
        if limit < 0 or offset < 0:
            raise invalid("PAGE", f"page invalide : limit et offset comptent des assignments, pas {limit}, {offset}")
        if partner:
            d.checked_agent(partner)
            if among == "own":
                raise invalid("PARTNER", "un partenaire ne filtre que les délégations : given ou received, pas own")
        where: dict[str, Any] = {"given_by": id} if among == "given" else {"role": id, "delegation": among == "received"}
        if partner:
            where = {"given_by": id, "role": partner} if among == "given" else {"role": id, "given_by": partner}
        with self._lock:
            played = self._store.counted(role=id) > 0
        self._declarations.need(id, played)
        with self._declarations.naming():  # as `Assignments.list`
            with self._lock:
                born = self._store.born(id)
                if version is not None and among != "given":
                    pairs = [pair for pair, n in d.numbering(born).items() if n == version]
                    if not pairs:
                        raise not_found("VERSION", f"pas de version {version} de l'agent {id!r}")
                    where["born_of"] = pairs
                found = self._store.listed(archived=None, limit=limit, offset=offset, **where)
                total = self._store.counted(archived=None, **where)
                number = d.numbering(born) if among != "given" and found else {}
                of, names = self._reading.around(found)
            personas = self._declarations.names({a.entry.role for a in found})
            views = [
                AgentAssignment(
                    **dict(self._reading.shown(a, names, d.held(of.get(d.own(a), []), a.entry.role), personas)),
                    version=number[(a.entry.agent, a.entry.args)] if number else 0,
                )
                for a in found
            ]
            return AgentAssignments(assignments=self._reading.named(views), total=total)

    def delegations(self, id: str) -> AgentDelegations:
        """The delegations of the agent `id` by partner, over the whole history: how many it gave and received, and, for each agent it gave
        to or received from, how many each way, the most delegations first. One read of the ledger, no session; refused as
        `assignments` refuses (INVALID `AGENT`, NOT_FOUND for an agent nobody declares, plays or gives a post). The names are read
        with the lock released."""
        d.checked_agent(id)
        with self._lock:
            played = set(self._store.roles())
            given, received = self._store.delegations(id)
        self._declarations.need(id, id in played)
        known = self._declarations.organisation({*played, id})
        rows = d.partners(given, received, known.names)
        return AgentDelegations(
            given=sum(given.values()),
            received=sum(received.values()),
            partners=[
                DelegationPartner(
                    agent=a,
                    agent_name=n,
                    given=g,
                    received=r,
                    title=known.title(a),
                    description=known.description(a),
                    has_face=a in known.personas.faced,
                )
                for a, n, g, r in rows
            ],
        )

    def costs(self, id: str, since: str | None = None, until: str | None = None, version: int | None = None) -> AgentCosts:
        """What a session of `id` costs: the mean, the median, the p90 and the histogram of the cost of its sessions, their usual range
        (kernel.usual) and their cost day by day, and what its delegations cost (given in the window, by the day they were born, the tree of each: its own sessions and
        what it delegated in its turn) beside its own sessions. A session alone (its sub-sessions and delegations are other sessions), counted whole on the day it started, in the
        window `since`..`until` (days, both included; by default the last `d.DEFAULT_DAYS` days up to today, `since=""` from the first
        session), of the assignments born of `version` (`AgentVersion.number`) when given. The ledger and the files that say an agent
        exists; the lock is not held for them."""
        d.checked_agent(id)
        first, last = d.window(since, until, self._clock())
        with self._lock:
            held = self._store.listed(role=id, archived=None)
            played = set(self._store.roles())
        self._declarations.need(id, bool(held))
        known = self._declarations.organisation({*played, id})
        if version is not None:
            number = {a.entry.id: v.number for v in d.versions(held) for a in v.assignments}
            held = [a for a in held if number[a.entry.id] == version]
            if not held:
                raise not_found("VERSION", f"pas de version {version} de l'agent {id!r}")
        with self._lock:
            sessions = self._store.session_costs([a.entry.id for a in held if a.entry.id is not None]) if held else []
            given = self._store.given([d.parse_owner(d.own(a)) for a in held]) if held else []
            given = [g for g in given if g[1] != id and d.within(g[2], first, last)]
            trees = self._store.measured([g[0] for g in given])
            runs = {d.own(a): 0 for a in held if d.within(a.entry.born_at, first, last)}
            for owner, _, _, n, _, _ in sessions:
                if owner in runs:
                    runs[owner] += n
        ended = {key(d.parse_owner(o.owner)): o.outcome for w in self._works(id) for o in w.owners}
        chosen = [(at, cost) for _, at, cost, _, _, _ in sessions if d.within(at, first, last)]
        points = [
            CostPoint(session=sid, at=at, cost_usd=cost, live=live)
            for _, at, cost, _, sid, live in reversed(sessions)
            if d.within(at, first, last)
        ]
        own = round(sum(c for _, c in chosen), 4)
        given_trees = d.delegated([(role, trees.get(i, (0.0, []))[0]) for i, role, _ in given], own)
        return AgentCosts(
            agent=id,
            version=version,
            since=first,
            until=last,
            sessions=SessionCosts.of(d.distribution([c for _, c in chosen]), usual_range([c for _, c in chosen])),
            points=points,
            series=[CostDay.of(x) for x in d.series(chosen, first, last)],
            own_usd=own,
            delegated_usd=round(sum(x.cost_usd for x in given_trees), 4),
            delegations=[DelegatedCosts.of(x, known.names, known.title(x.agent), known.description(x.agent)) for x in given_trees],
            runs=RunsToSolve.of(d.runs_to_solve([(ended.get(key(a.entry.owner), ""), runs[d.own(a)]) for a in held if d.own(a) in runs])),
        )

    def skill_usage(self, id: str) -> list[SkillUsage]:
        """The skills installed on the agent `id`, and those it called without, each with its calls over all its sessions, archived ones
        too, and the start of the run of its last call (ADR 0066). The streams of its ended runs are read once, then kept
        by Session (`skill_calls`); those of its live runs at each read, with the lock released."""
        d.checked_agent(id)
        calls = [(k.name, k.calls, k.last) for k in self._sessions.skill_calls(role=id)]
        installed = self._skills.read(id) if self._declarations.text(id) else []
        known = self._upstream.skills.installable()
        why = self._skills.uncallable(id)
        return [
            SkillUsage(
                name=n,
                installed=n in installed,
                in_catalogue=n in known,
                calls=c,
                last_used=at,
                never_used=c == 0,
                uncallable=why.get(n, ""),
            )
            for n, c, at in words.tally(installed, calls)
        ]

    def calls(self, day: str) -> list[AgentCalls]:
        """What the runs of the UTC day `day` called (`Sessions.calls`), each under the agent that plays its session; a session no
        agent plays is left out."""
        ran = self._sessions.calls(day)
        players = self._players(r.session for r in ran)
        return [
            AgentCalls(
                player=p.persona.id, player_name=p.persona.name, has_face=p.persona.has_face, at=r.at, skills=r.skills, servers=r.servers
            )
            for r in ran
            if (p := players.get(r.session))
        ]

    def learning_brief(self, id: str, req: Learning) -> str:
        """What a learning of the agent `id` is told (ADR 0042, D8): its file now and the assignments `req` chooses, with their versions,
        as data only. INVALID for a bad id; NOT_FOUND for an agent nobody declares and no assignment plays; refused (NOTHING) when
        there is nothing to read. The ledger is read under the lock, the files outside it."""
        d.checked_agent(id)
        with self._lock:
            held = self._store.listed(role=id, archived=None)
        mine, error = self._declarations.declaration(id)
        if mine is None and not error and not held:
            raise not_found("UNKNOWN", f"pas d'agent {id!r} : l'instance ne le déclare pas, aucune affectation ne le joue")
        now = d.fingerprint((mine or Agent(id)).kept()) if mine and not error else ""
        chosen = learning.chosen(held, req.among, req.last, now)
        if not chosen:
            raise refused(
                "NOTHING",
                f"aucune affectation de {id!r} à relire"
                + (" n'est née de sa version d'aujourd'hui : relisez les dernières, ou toutes" if held else ""),
            )
        return learning.brief(id, self._declarations.name(id), self._declarations.text(id), chosen, req.among, req.last)
