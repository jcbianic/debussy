"""pages: `Pages`, what the edges show of the instance's agents: the page of all of them, the page of one, its face, and what those of a team
keep. Private to the brick: `Assignments` has a verb of the same name for each.

    .agents()                     every agent declared or played, with its assignments counted, the departments and the posts
    .agent(id)                    one of them: its settings, its posts, its versions, its conversations, the threads about it, its connectors
    .face(id)                     the image its persona names, in the instance's repository
    .team_documents(owner, caller)   what the agents of a team keep

It writes nothing. The ledger is read under its lock, which is released before a file or a brick above is."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from debussy.agent import identity
from debussy.agent import model as d
from debussy.agent.chains import Chains
from debussy.agent.connections import Connections
from debussy.agent.conversation import live
from debussy.agent.declarations import Declarations
from debussy.agent.harnesses import Harnesses
from debussy.agent.identity import Agent
from debussy.agent.reading import Reading
from debussy.agent.store import AssignmentStore
from debussy.agent.views import (
    AgentCounts,
    AgentDetail,
    AgentListing,
    AgentPost,
    AgentRecruit,
    AgentSettings,
    AgentVersion,
    AssignmentView,
    DepartmentView,
    KeptPath,
    Place,
    TeamDocuments,
    TeamKeeper,
)
from debussy.kernel.caller import DIRECTOR, Caller, is_director, key
from debussy.kernel.errors import invalid, not_found
from debussy.library import Upstream, flat
from debussy.session import Sessions


class Pages:
    def __init__(
        self,
        agents: Path | None,
        store: AssignmentStore,
        lock: Any,
        sessions: Sessions,
        declarations: Declarations,
        harnesses: Harnesses,
        reading: Reading,
        connections: Connections,
        chains: Chains,
        upstream: Upstream,
        *,
        labels: Mapping[str, str],
        posts: Callable[[], Sequence[AgentPost]],
        recruits: Callable[[], Sequence[AgentRecruit]],
        members: Callable[[str], tuple[str, Sequence[str]] | None],
        places: Callable[[Sequence[str]], Mapping[str, str]],
    ):
        """`lock`: the ledger's; `harnesses`: what an agent's settings may be; `connections`: the servers it uses; `chains`: whose team a
        session works for; `upstream`: the skills the instance holds; `labels`: what a person reads for each kind of post; `posts`,
        `recruits`: every post the bricks above give, and the agents their teams list that hold none; `members`: the team of an owner, as
        its key and its agents; `places`: what an owner is called. The bricks above are never asked under the lock."""
        self._agents, self._store, self._lock, self._sessions = agents, store, lock, sessions
        self._declarations, self._harnesses, self._reading = declarations, harnesses, reading
        self._connections, self._chains, self._upstream = connections, chains, upstream
        self._labels, self._posts, self._recruits, self._members, self._places = labels, posts, recruits, members, places

    def agents(self) -> AgentListing:
        """Every agent the instance declares, or an assignment plays, by id: the instance's declaration (a file that does not read says why), with how many assignments have it and what they cost.
        Files are read, the lock is not held for it."""
        with self._lock:
            held = self._store.by_role()
        posts = list(self._posts())
        named = self._declarations.referents(posts)
        known = self._declarations.organisation({*held, *named.values()})
        wanted = {id: mine.skills or () for id, (mine, _) in known.declared.items() if mine is not None and mine.skills}
        has = self._upstream.skills.installable() if wanted else set()  # one reading for the whole listing
        return AgentListing(
            agents=[known.view(id, *held.get(id, (0, 0.0)), [n for n in wanted.get(id, ()) if n not in has]) for id in known.declared],
            departments=[DepartmentView(department=name, agents=ids) for name, ids in d.departments(known.department, known.names)],
            places=Place.places([p.model_copy(update={"agent": named[p.agent]}) for p in posts], list(self._recruits()), self._labels),
        )

    def _missing(self, agent: Agent | None) -> list[str]:
        """The skills `agent` installs that the instance does not hold (`Skills.needs`: not `here`). Read for an agent's page
        alone, with the lock released: the listing, which the console polls, asks once for all its agents (`Skills.installable`)."""
        return [n.name for n in self._upstream.skills.needs(agent.skills or ()) if n.state != "here"] if agent is not None else []

    def agent(self, id: str) -> AgentDetail:
        """One agent, as `agents` lists it, with the posts it holds (as the bricks above say them), its versions (`model.numbered`), newest
        first, and `counts`, how many each of its tabs holds (exact counts of the ledger). Its assignments are no part of it, however
        many: `AgentTrace.assignments` pages them, its delegations too. Only what an agent's conversations are made of is read of its
        assignments, those born with the thread `talk`. An agent nobody declares is read by its assignments and its posts; NOT_FOUND
        without any. The files are read with the lock released."""
        d.checked_agent(id)
        with self._declarations.naming():  # as `Assignments.list`
            with self._lock:
                lineage = self._store.lineage(id)
                talked = self._store.listed(role=id, thread="talk", archived=None)
                given = self._store.counted(given_by=id)
                received = self._store.counted(role=id, delegation=True)
                of, names = self._reading.around(talked)
                played = set(self._store.roles())
            self._declarations.need(id, bool(lineage))
            known = self._declarations.organisation({*played, id})
            mine, error = known.declared[id]
            posts = [p for p in self._declarations.posts() if p.agent == id]
            versions = d.numbered(lineage)
            now = d.fingerprint((mine or Agent(id)).kept()) if mine and not error else ""
            mine_ = [a for a in talked if is_director(a.entry.owner)]
            elsewhere = [a for a in talked if not (is_director(a.entry.owner) or a.entry.owner.kind == "assignment")]
            personas = self._declarations.names({id})
            shown = {a.entry.id: self._reading.shown(a, names, d.held(of.get(d.own(a), []), id), personas) for a in (*mine_, *elsewhere)}
            talks = [shown[a.entry.id] for a in mine_]  # « Converser » is the ADR 0050's: the Director's, at the instance
            every = [shown[a.entry.id] for a in talked if a.entry.id in shown]
            owners = self._reading.owner_names({key(a.entry.owner) for a in talked})  # one ask of the port for the page, the lock released
            every = self._reading.named(every, owners)
            places = {k: owners[k] for k in {c.owner for c in every} if k in owners} if elsewhere else {}
            about = self._discussions(id, names)
            count = sum(n for _, _, n, _, _ in lineage)
            return AgentDetail(
                agent=known.view(id, count, sum(c for *_, c in lineage), self._missing(mine)),
                settings=AgentSettings.of(mine, self._harnesses.model(mine)),
                harnesses=self._harnesses.offered(mine, any(p.on_duty for p in posts)),
                posts=posts,
                versions=[AgentVersion.of(v, now) for v in versions],
                counts=AgentCounts(
                    missions=count,
                    versions=len(versions),
                    given=given,
                    received=received,
                ),
                conversations=every,
                places=places,
                conversation=live(talks),
                discussions=about,
                discussion=live(about),
                file=self._declarations.text(id),
                connectors=self._connections._of(id, mine, error, known.mcp_problem),
            )

    def _discussions(self, id: str, names: Mapping[str, str]) -> list[AssignmentView]:
        """The threads about the agent `id` with a steward above (those born with the thread `about:<id>`, owned by an assignment), newest first."""
        with self._lock:
            found = [a for a in self._store.listed(thread=f"about:{id}", archived=None) if a.entry.owner.kind == "assignment"]
            sessions = self._sessions.find(owners=[d.own(a) for a in found], archived=None) if found else []
        personas = self._declarations.names({a.entry.role for a in found})
        return [self._reading.shown(a, names, d.held([s for s in sessions if s.owner == d.own(a)], a.entry.role), personas) for a in found]

    def face(self, id: str) -> Path:
        """The image the agent's persona names (`face`), in the instance's repository: NOT_FOUND when it names none or there is no such
        file, INVALID when it names no image, or a file outside the repository (through a link). Its file and that image alone are read."""
        _, error = self._declarations.declaration(d.checked_agent(id))
        persona = self._declarations.today().persona.get(id)
        face = persona.face if persona is not None else None
        if not face or self._agents is None:
            raise not_found("NO_FACE", error or f"l'agent {id!r} n'a pas de visage : la persona qui le joue n'en nomme pas (face)")
        repository = self._agents.parent.resolve()
        path = (repository / face).resolve()
        if not path.is_file():  # the exact path first; a library's avatar is written flat (`flat`)
            path = (repository / flat(face)).resolve()
        if not identity.an_image(face) or not path.is_relative_to(repository):
            raise invalid("FACE", f"{face} : le visage est une image du dépôt de l'instance ({', '.join(identity.FACES)})")
        if not path.is_file():
            raise not_found("NO_FACE", f"{face} : aucun fichier de ce nom dans le dépôt de l'instance")
        return path

    def team_documents(self, owner: str = "", caller: Caller = DIRECTOR) -> TeamDocuments:
        """What the agents of a team keep (ticket 420): the team of `owner` (`<kind>:<ref>`), else of the root of the caller's chain (the one
        `OUT_OF_TEAM` reads). The keepers are the team's agents that keep a path, sorted by name. A team that keeps nothing answers with
        none. Refused as invalid when no owner is given and the caller has no team, as not found for an owner no team answers to. The
        ports and the files are read with the lock released."""
        given = owner.strip()
        root = given or (self._chains.roots([caller.ref]).get(caller.ref, ("", False, ""))[0] if caller.kind == "session" else "")
        found = self._members(root) if root else None
        if found is None:
            if given:
                raise not_found("OWNER", f"{given} n'a pas d'équipe : donnez un propriétaire connu, `--owner <kind>:<ref>`")
            raise invalid("OWNER", "aucune équipe pour cet appelant : donnez le propriétaire de l'équipe, `--owner <kind>:<ref>`")
        key, agents = found
        keepers = self._declarations.keepers()
        mine = [id for id in dict.fromkeys(agents) if id in keepers]
        names = self._declarations.names(mine)
        rows = [
            TeamKeeper(agent=id, agent_name=names[id], kept=[KeptPath(path=k.path, mode=k.mode) for k in keepers[id].owns or ()])
            for id in mine
        ]
        rows.sort(key=lambda r: (r.agent_name.casefold(), r.agent))
        return TeamDocuments(owner=key, owner_name=self._places([key]).get(key, key), keepers=rows)
