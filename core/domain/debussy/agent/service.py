"""service: `Assignments`, the deep module of the Agent brick. Its table and the sessions it starts sit behind its verbs:

  tell(req, caller)          a message to an agent, by its name; with a birth, the agent of that name, role and owner, born first if
                             there is none (then its first session started with its brief and the message); told through its current
                             session, which `Sessions.tell` starts, resumes, queues or holds
  birth(name, birth, caller) the agent of that name, role and owner, or one born: an agent that owns before it speaks, with no session
  get(key)                   an agent, archived or not, with its current session (`Sessions.held`), and all its sessions
  list(owner=, role=, archived=)   the assignments not archived (by default), newest first, a page of them and how many match
  owned(owner)               what an owner has through its assignments: its assignments, archived ones too, and all their sessions
  owned_by(owners)           the same for many owners, in two reads (a page that polls them all)
  agents()                   every agent declared, by the core and the instance, each completed, with its assignments and what they cost
                             (a read of files: not for a page that polls)

An agent's sessions are owned by `assignment:<id>`, an opaque kind for Session (ADR 0016): the agent starts them, Session runs them. The
ledger's lock guards its connection, nothing else: `Sessions.tell` is called with it released (it launches a process once its own
transaction is committed). A birth is one transaction, its first session another: Session's, addressed by the agent's owner key and
role, which picks its current session or starts it (two first messages at once end as one session told both)."""

from __future__ import annotations

import json
import tomllib
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import cast

from debussy.agent import identity
from debussy.agent import model as d
from debussy.agent.identity import AGENTS, FORMER, Agent
from debussy.agent.model import AssignmentEntry, Listed
from debussy.agent.store import AssignmentStore
from debussy.agent.views import AgentListing, AgentView, AssignmentDetail, AssignmentListing, AssignmentTell, AssignmentView, Birth, Owned
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import now
from debussy.kernel.errors import DomainError, invalid, not_found
from debussy.kernel.sqlite import Ledger
from debussy.session import Attachment, Effort, Sessions, SessionView, Start, Tell, Told


class Assignments:
    def __init__(
        self, ledger: Ledger, sessions: Sessions, *, agents: Path | None = None, core: Sequence[Agent] = (), clock: Callable[[], str] = now
    ):
        """`agents`: the instance's `agents/` folder, where it declares its agents (None: Debussy runs bare, no instance declares any);
        `core`: the agents the bricks above declare in their code, the ones `agents()` lists first."""
        self._store, self._sessions, self._agents, self._clock = AssignmentStore(ledger), sessions, agents, clock
        self._core = {r.id: r for r in core}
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

    def declared(self) -> list[str]:
        """The agents the instance declares, a file each in its `agents/` (a read of files: not for a page that polls)."""
        return sorted(p.stem for p in self._agents.glob("*.toml")) if self._agents is not None else []

    def agents(self) -> AgentListing:
        """Every agent the core or the instance declares, by id: the core's declaration completed by the instance's file (a file that
        does not read leaves the core's and says why), with how many assignments have it and what they cost. Files are read, the lock is not
        held for it."""
        found: dict[str, tuple[Agent | None, Agent | None, str]] = {r.id: (r, None, "") for r in self._core.values()}
        folder = self._agents
        for path in sorted(folder.glob("*.toml")) if folder else []:
            mine, error = None, ""
            try:
                mine = _declared_by(path.parent, path.stem)
            except DomainError as e:
                error = e.why
            found[path.stem] = (found.get(path.stem, (None, None, ""))[0], mine, error)
        with self._lock:
            held = self._store.listed(archived=None)
        count = {role: [x for x in held if x.entry.role == role] for role in found}
        return AgentListing(
            agents=[
                AgentView.of(id, core, mine, error, len(count[id]), sum(x.cost_usd for x in count[id]))
                for id, (core, mine, error) in sorted(found.items())
            ]
        )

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

    def _declared(self, birth: Birth | None) -> Agent | None:
        """The role a birth gives, read before the lock (a file): the core's declaration completed by the instance's, then by the brick
        above's. A role declared nowhere is a bare one: Claude Code's defaults."""
        if birth is None:
            return None
        instance = _declared_by(self._agents, birth.role) if self._agents is not None else None
        return (birth.default or Agent(birth.role)).over(instance).over(birth.over)

    def _resolve(self, name: str, birth: Birth | None, role: Agent | None, caller: Caller) -> Listed:
        """Inside a transaction: the agent a request names, or the one it makes born (`model.target`) with its declared `role`."""
        found = self._store.assignment(name) if name else None
        owner = self._owner(birth.owner) if birth is not None else None
        a = d.target(name, found, birth.role if birth else "", owner)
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


def _declared_by(folder: Path, id: str) -> Agent | None:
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
    return identity.parse(id, data, str(path))
