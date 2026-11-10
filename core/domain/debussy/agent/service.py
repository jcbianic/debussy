"""service: `Assignments`, the deep module of the Agent brick. Its table and the sessions it starts sit behind its verbs:

  tell(req, caller)          a message to an agent, by its name; with a birth, the agent of that name, role and owner, born first if
                             there is none (then its first session started with its brief and the message); told through its current
                             session, which `Sessions.tell` starts, resumes, queues or holds
  birth(name, birth, caller) the agent of that name, role and owner, or one born: an agent that owns before it speaks, with no session
  get(key)                   an agent, archived or not, with its current session (`Sessions.held`), and all its sessions
  list(owner=, role=, archived=)   the assignments not archived (by default), newest first, a page of them and how many match
  owned(owner)               what an owner has through its assignments: its assignments, archived ones too, and all their sessions
  owned_by(owners)           the same for many owners, in two reads (a page that polls them all)
  functions()                each agent the core or the instance declares, by id, with its function ("": none): what a brick above
                             checks the agents it puts at a post against (a read of files: not for a page that polls)
  agents()                   every agent declared, by the core and the instance, or played, each completed, with its assignments and
                             what they cost (a read of files: not for a page that polls)
  agent(id)                  one agent: its identity, the posts it holds, its assignments each with its version, its versions, and the
                             comparison of each post it holds (a read of its file, and of the bricks above's: the same)
  compared(id)               the agents of each post it holds compared on the post's assignments (ADR 0042, D9), by agent and by
                             version: their number, their outcomes, the means of their cost, duration and the Director's interventions
  face(id)                   the image its persona names, in the instance's repository (a file)

An agent's sessions are owned by `assignment:<id>`, an opaque kind for Session (ADR 0016): the agent starts them, Session runs them. The
ledger's lock guards its connection, nothing else: `Sessions.tell` is called with it released (it launches a process once its own
transaction is committed). A birth is one transaction, its first session another: Session's, addressed by the agent's owner key and
role, which picks its current session or starts it (two first messages at once end as one session told both)."""

from __future__ import annotations

import json
import tomllib
from collections.abc import Callable, Sequence
from dataclasses import asdict
from pathlib import Path
from typing import cast

from debussy.agent import identity
from debussy.agent import model as d
from debussy.agent.identity import AGENTS, FORMER, Agent
from debussy.agent.model import AssignmentEntry, Listed
from debussy.agent.store import AssignmentStore
from debussy.agent.views import (
    AgentAssignment,
    AgentComparisons,
    AgentDetail,
    AgentListing,
    AgentPost,
    AgentVersion,
    AgentView,
    AssignmentDetail,
    AssignmentListing,
    AssignmentTell,
    AssignmentView,
    Birth,
    ComparedAgent,
    ComparedVersion,
    Owned,
    PostComparison,
    PostWork,
)
from debussy.kernel.caller import DIRECTOR, Caller, key
from debussy.kernel.clock import now
from debussy.kernel.errors import DomainError, invalid, not_found
from debussy.kernel.sqlite import Ledger
from debussy.session import Attachment, Effort, Sessions, SessionView, Start, Tell, Told


class Assignments:
    def __init__(
        self,
        ledger: Ledger,
        sessions: Sessions,
        *,
        agents: Path | None = None,
        core: Sequence[Agent] = (),
        functions: Sequence[str] = (),
        posts: Callable[[str], Sequence[AgentPost]] = lambda id: (),
        works: Callable[[str], Sequence[PostWork]] = lambda id: (),
        clock: Callable[[], str] = now,
    ):
        """`agents`: the instance's `agents/` folder, where it declares its agents (None: Debussy runs bare, no instance declares any);
        `core`: the agents the bricks above declare in their code, the ones `agents()` lists first; `functions`: the words of the posts
        the bricks above give, one of which an agent's function is (ADR 0042, D4); `posts`: the posts an agent holds, read by the bricks
        above that give them (a read of their ledger: this brick names none of them); `works`: the work of the posts an agent holds that
        a brick above can compare (ADR 0042, D9), as it says it."""
        self._store, self._sessions, self._agents, self._clock = AssignmentStore(ledger), sessions, agents, clock
        self._core, self._functions, self._posts, self._works = {r.id: r for r in core}, tuple(functions), posts, works
        self._lock = ledger.lock

    # ------------------------------------------------------------------------------------------------------------------ writes

    def tell(self, req: AssignmentTell, caller: Caller = DIRECTOR) -> Told:
        role = self._declared(req.birth)
        with self._lock, self._store.transaction():
            a = self._resolve(req.name.strip(), req.birth, role, caller)
        return self._speak(a, req.text.strip(), caller, req.files)

    def birth(self, name: str, birth: Birth, caller: Caller = DIRECTOR) -> AssignmentView:
        role = self._declared(birth)
        with self._lock, self._store.transaction():
            a = self._resolve(name.strip(), birth, role, caller)
            return self._view(a)

    # ------------------------------------------------------------------------------------------------------------------- reads

    def functions(self) -> dict[str, str]:
        """Each agent the core or the instance declares, by id, with its function, the core's completed by the instance's ("": none; a
        file that does not read leaves the core's). Files are read, the lock is not held for it."""
        found = {}
        for id in sorted({*self._core, *self._files()}):
            core, mine, _ = self._declarations(id)
            found[id] = (core or Agent(id)).over(mine).function or ""
        return found

    def _files(self) -> list[str]:
        """The agents the instance declares, a file each in its `agents/`."""
        return sorted(p.stem for p in self._agents.glob("*.toml")) if self._agents is not None else []

    def agents(self) -> AgentListing:
        """Every agent the core or the instance declares, or an assignment plays, by id: the core's declaration completed by the
        instance's file (a file that does not read leaves the core's and says why), with how many assignments have it and what they cost.
        Files are read, the lock is not held for it."""
        with self._lock:
            held = self._store.listed(archived=None)
        ids = sorted({*self._core, *self._files(), *(x.entry.role for x in held)})
        return AgentListing(agents=[self._identity(id, [x for x in held if x.entry.role == id]) for id in ids])

    def agent(self, id: str) -> AgentDetail:
        """One agent, as `agents` lists it, with its assignments (archived ones too), each with the version of the agent it was born of
        and its current session, the posts it holds (as the bricks above say them), and its versions (`model.versions`), newest first.
        An agent nobody declares is read by its assignments and its posts; NOT_FOUND without any. Its file is read with the lock released."""
        d.checked_agent(id)
        with self._lock:
            held = self._store.listed(role=id, archived=None)
            sessions = self._sessions.find(role=id, archived=None) if held else []  # by its role: its owners may be thousands
            asked = [a.entry.requester.ref for a in held if a.entry.requester.kind == "session"]
            names = self._sessions.names(asked) if asked else {}
        core, mine, error = self._declarations(id)
        posts = list(self._posts(id))
        if core is None and mine is None and not error and not held and not posts:
            raise not_found(
                "UNKNOWN",
                f"pas d'agent {id!r} : ni le core ni l'instance ne le déclarent, aucune affectation ne le joue, il ne tient aucun poste",
            )
        of: dict[str, list[SessionView]] = {}
        for s in sessions:
            of.setdefault(s.owner, []).append(s)
        versions = d.versions(held)
        number = {a.entry.id: v.number for v in versions for a in v.assignments}
        now = d.fingerprint((core or Agent(id)).over(mine).kept()) if (core or mine) and not error else ""
        return AgentDetail(
            agent=self._identity(id, held, (core, mine, error)),
            posts=posts,
            assignments=[
                AgentAssignment(**dict(AssignmentView.of(a, names, d.held(of.get(_own(a), []), id))), version=number[a.entry.id])
                for a in held
            ],
            versions=[AgentVersion.of(v, now) for v in versions],
            comparisons=self.compared(id).posts,
        )

    def compared(self, id: str) -> AgentComparisons:
        """The agents of each post `id` holds compared on the post's assignments (ADR 0042, D9), the posts' work as the bricks above
        that give them say it (`works`): what each assignment's tree cost and how long a run of it went, read here; how its owner's work
        ended and how often the Director stepped in, theirs. Their files are read, the lock is not held for it."""
        return AgentComparisons(posts=[self._compare(w) for w in self._works(d.checked_agent(id))])

    def face(self, id: str) -> Path:
        """The image the agent's persona names (`face`), in the instance's repository: NOT_FOUND when it names none or there is no such
        file, INVALID when it names no image, or a file outside the repository (through a link). Its file and that image alone are read."""
        core, mine, error = self._declarations(d.checked_agent(id))
        face = (core or Agent(id)).over(mine).persona.face
        if not face or self._agents is None:
            raise not_found("NO_FACE", error or f"l'agent {id!r} n'a pas de visage : face, dans son [persona]")
        repository = self._agents.parent.resolve()
        path = (repository / face).resolve()
        if not identity.an_image(face) or not path.is_relative_to(repository):
            raise invalid("FACE", f"{face} : le visage est une image du dépôt de l'instance ({', '.join(identity.FACES)})")
        if not path.is_file():
            raise not_found("NO_FACE", f"{face} : aucun fichier de ce nom dans le dépôt de l'instance")
        return path

    def get(self, key: str) -> AssignmentDetail:
        with self._lock:
            a = self._need(key)
            return AssignmentDetail(assignment=self._view(a), sessions=self._sessions.find(owner=_own(a), archived=None))

    def list(self, *, owner: str = "", role: str = "", archived: bool | None = False, limit: int = 0, offset: int = 0) -> AssignmentListing:
        """The assignments, newest first, narrowed by what is given (`archived`: by default the assignments not archived, True the archived ones,
        None all). A page: `limit` assignments (0: all) after `offset` skipped; `total` says how many match, whatever the page."""
        if limit < 0 or offset < 0:
            raise invalid("PAGE", f"page invalide : limit et offset comptent des assignments, pas {limit}, {offset}")
        o = self._owner(owner) if owner else None
        with self._lock:
            found = self._store.listed(owner=o, role=role, archived=archived, limit=limit, offset=offset)
            total = self._store.counted(owner=o, role=role, archived=archived)
            return AssignmentListing(assignments=[self._view(a) for a in found], total=total)

    def owned(self, owner: str) -> Owned:
        """What `owner` has through its assignments (archived ones too, newest first) and all their sessions, newest first: what a brick
        above shows of the assignments it owns, and through `Owned.current`, the session of the one in a role."""
        return self.owned_by([owner])[owner]

    def owned_by(self, owners: Sequence[str]) -> dict[str, Owned]:
        """`owned` for each of `owners`, in two reads of the ledger whatever their number: what a page that polls many owners at once
        reads. Each agent's current session is the pick `Sessions.held` makes, applied to the sessions read."""
        parsed = {o: self._owner(o) for o in dict.fromkeys(owners)}
        with self._lock:
            found = self._store.listed(owners=list(parsed.values())) if parsed else []
            sessions = self._sessions.find(owners=[_own(a) for a in found], archived=None) if found else []
            asked = [a.entry.requester.ref for a in found if a.entry.requester.kind == "session"]
            names = self._sessions.names(asked) if asked else {}
        of: dict[str, list[SessionView]] = {}
        for s in sessions:
            of.setdefault(s.owner, []).append(s)
        result = {}
        for text, o in parsed.items():
            mine = [a for a in found if a.entry.owner == o]
            assignments = [AssignmentView.of(a, names, d.held(of.get(_own(a), []), a.entry.role)) for a in mine]
            theirs = [s for a in mine for s in of.get(_own(a), [])]
            result[text] = Owned(assignments=assignments, sessions=sorted(theirs, key=lambda s: s.started_at, reverse=True))
        return result

    # --------------------------------------------------------------------------------------------------------------- internals

    def _compare(self, work: PostWork) -> PostComparison:
        """A post's agents compared on the assignments of its owners: its holders in its order, then the agents it no longer holds
        whose assignments are among them; each tallied, then by version (numbered among all the agent's assignments), newest first."""
        told = {key(d.parse_owner(o.owner)): o for o in work.owners}
        owners = [d.parse_owner(o) for o in told]
        with self._lock:
            held = self._store.listed(owners=owners, archived=None) if owners else []
            played = sorted({a.entry.role for a in held})
            theirs = {r: self._store.listed(role=r, archived=None) for r in played}
            measured = self._store.measured([a.entry.id for a in held if a.entry.id is not None])
        at = self._clock()
        number = {a.entry.id: v.number for x in theirs.values() for v in d.versions(x) for a in v.assignments}
        done: dict[str, list[d.Done]] = {}
        for a in held:
            cost, runs = measured.get(a.entry.id or 0, (0.0, []))
            w = told[key(a.entry.owner)]
            x = d.Done(a.entry.role, number[a.entry.id], cost, d.worked(runs, at), w.outcome, w.interventions)
            done.setdefault(a.entry.role, []).append(x)
        holders = {h.agent: h for h in work.holders}
        agents = []
        for id in [*holders, *(r for r in played if r not in holders)]:
            mine = done.get(id, [])
            core, instance, _ = self._declarations(id)
            h = holders.get(id)
            versions = [
                ComparedVersion(number=n, **asdict(d.tally([x for x in mine if x.version == n])))
                for n in sorted({x.version for x in mine}, reverse=True)
            ]
            agents.append(
                ComparedAgent(
                    agent=id,
                    name=(core or Agent(id)).over(instance).persona.name or "",
                    weight=h.weight if h else 0,
                    share=h.share if h else 0,
                    versions=versions,
                    **asdict(d.tally(mine)),
                )
            )
        return PostComparison(scope=work.scope, scope_name=work.scope_name, post=work.post, function=work.function, agents=agents)

    def _declarations(self, id: str) -> tuple[Agent | None, Agent | None, str]:
        """The agent `id` as the core and the instance declare it (None: not there), and why the instance's file does not read."""
        try:
            return self._core.get(id), _declared_by(self._agents, id, self._functions) if self._agents is not None else None, ""
        except DomainError as e:
            return self._core.get(id), None, e.why

    def _identity(self, id: str, held: Sequence[Listed], declared: tuple[Agent | None, Agent | None, str] | None = None) -> AgentView:
        """The agent `id` as the core and the instance declare it, with the assignments that play it (`held`) and what they cost."""
        core, mine, error = declared or self._declarations(id)
        return AgentView.of(id, core, mine, error, len(held), sum(x.cost_usd for x in held))

    def _declared(self, birth: Birth | None) -> Agent | None:
        """The role a birth gives, read before the lock (a file): the core's declaration completed by the instance's, then by the brick
        above's. A role declared nowhere is a bare one: Claude Code's defaults."""
        if birth is None:
            return None
        instance = _declared_by(self._agents, birth.role, self._functions) if self._agents is not None else None
        return (birth.default or Agent(birth.role)).over(instance).over(birth.over)

    def _resolve(self, name: str, birth: Birth | None, role: Agent | None, caller: Caller) -> Listed:
        """Inside a transaction: the agent a request names, or the one it makes born (`model.target`) with its declared `role`."""
        found = self._store.assignment(name) if name else None
        owner = self._owner(birth.owner) if birth is not None else None
        a = d.target(name, found, owner)
        if a is not None:
            return a
        assert birth is not None and owner is not None and role is not None
        entry = AssignmentEntry(
            name=name or self._store.free_name(birth.role),
            born_at=self._clock(),
            role=birth.role,
            owner=owner,
            requester=caller,
            title=birth.title,
            model=role.model or "",
            effort=role.effort or "",
            cwd=birth.cwd,
            brief=birth.brief.strip(),
            args=json.dumps(role.args(), ensure_ascii=False),
            agent=role.kept(),
        )
        return Listed(self._store.add(entry))

    def _speak(self, a: Listed, text: str, caller: Caller, files: Sequence[Attachment] = ()) -> Told:
        """`text` told to the agent's current session, the one it holds in its role (`Sessions.held`); while it has none, Session starts
        it in the same transaction, bearing the agent's name when it is free, its brief told before the text."""
        e = a.entry
        start = Start(
            title=e.title,
            model=e.model,
            effort=cast(Effort, e.effort),
            cwd=e.cwd,
            instructions=e.brief,
            args=json.loads(e.args) if e.args else [],
        )
        return self._sessions.tell(Tell(owner=_own(a), role=e.role, name=e.name, text=text, files=list(files), start=start), caller)

    def _owner(self, text: str) -> d.Owner:
        """The owner a request names; an agent owner by `assignment:<id>` or by its name, kept by its id."""
        o = d.parse_owner(text)
        if o.kind != "assignment":
            return o
        with self._lock:
            found = self._store.assignment(o.ref) or self._store.assignment(f"assignment:{o.ref}")
        if found is None:
            raise not_found("OWNER", f"pas d'agent {o.ref!r} pour owner")
        return d.Owner("assignment", str(found.entry.id))

    def _need(self, key: str) -> Listed:
        a = self._store.assignment(key.strip())
        if a is None:
            raise not_found("UNKNOWN", f"pas d'agent {key!r}")
        return a

    def _view(self, a: Listed) -> AssignmentView:
        r = a.entry.requester
        names = self._sessions.names([r.ref]) if r.kind == "session" else {}
        return AssignmentView.of(a, names, self._sessions.held(_own(a), a.entry.role))


def _own(a: Listed) -> str:
    """The owner its sessions are given: the agent itself."""
    return f"assignment:{a.entry.id}"


def _declared_by(folder: Path, id: str, functions: Sequence[str]) -> Agent | None:
    """The agent `<folder>/<id>.toml` declares (the instance's `agents/`), None when there is no such file; INVALID when it does not
    read, or when the former `roles/<id>.toml` is still there (ADR 0042)."""
    d.checked_role(id)
    if (folder.parent / FORMER / f"{id}.toml").is_file():
        raise invalid("BAD_AGENT", f"{FORMER}/{id}.toml ne se lit plus : l'agent s'écrit {AGENTS}/{id}.toml")
    path = folder / f"{id}.toml"
    if not path.is_file():
        return None
    try:
        data = tomllib.loads(path.read_text())
    except tomllib.TOMLDecodeError as e:
        raise invalid("BAD_AGENT", f"{path} : {e}") from None
    return identity.parse(id, data, str(path), functions)
