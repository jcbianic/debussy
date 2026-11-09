"""service: `Agents`, the deep module of the Agent brick. Its table and the sessions it starts sit behind its verbs:

  tell(req, caller)          a message to an agent, by its name; with a birth, the agent of that name, role and owner, born first if
                             there is none (then its first session started with its brief and the message); told through its current
                             session, which `Sessions.tell` starts, resumes, queues or holds
  birth(name, birth, caller) the agent of that name, role and owner, or one born: an agent that owns before it speaks, with no session
  get(key)                   an agent, archived or not: its current session and all its sessions
  list(owner=, role=, archived=)   the agents not archived (by default), newest first, a page of them and how many match
  owned(owner)               what an owner has through its agents: its agents, archived ones too, and all their sessions

An agent's sessions are owned by `agent:<id>`, an opaque kind for Session (ADR 0016): the agent starts them, Session runs them. The
ledger's lock guards its connection, nothing else: `Sessions.tell` is called with it released (it launches a process once its own
transaction is committed), so a birth and its first session are two transactions, and a race between two first messages ends as a
message told to the session the other one started."""

from __future__ import annotations

from collections.abc import Callable
from typing import cast

from debussy.agent import model as d
from debussy.agent.model import AgentEntry, Listed
from debussy.agent.store import AgentStore
from debussy.agent.views import AgentDetail, AgentListing, AgentTell, AgentView, Birth, Owned
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import now
from debussy.kernel.errors import DomainError, invalid, not_found
from debussy.kernel.sqlite import Ledger
from debussy.session import Effort, Sessions, Start, Tell, Told


class Agents:
    def __init__(self, ledger: Ledger, sessions: Sessions, *, clock: Callable[[], str] = now):
        self._store, self._sessions, self._clock = AgentStore(ledger), sessions, clock
        self._lock = ledger.lock

    # ------------------------------------------------------------------------------------------------------------------ writes

    def tell(self, req: AgentTell, caller: Caller = DIRECTOR) -> Told:
        with self._lock, self._store.transaction():
            a = self._resolve(req.name.strip(), req.birth, caller)
        return self._speak(a, req.text.strip(), caller)

    def birth(self, name: str, birth: Birth, caller: Caller = DIRECTOR) -> AgentView:
        with self._lock, self._store.transaction():
            a = self._resolve(name.strip(), birth, caller)
            return self._view(a)

    # ------------------------------------------------------------------------------------------------------------------- reads

    def get(self, key: str) -> AgentDetail:
        with self._lock:
            a = self._need(key)
            sessions = self._sessions.list(owner=_own(a), archived=None).sessions
            return AgentDetail(agent=self._view(a), current=next((s for s in sessions if s.id == a.session), None), sessions=sessions)

    def list(self, *, owner: str = "", role: str = "", archived: bool | None = False, limit: int = 0, offset: int = 0) -> AgentListing:
        """The agents, newest first, narrowed by what is given (`archived`: by default the agents not archived, True the archived ones,
        None all). A page: `limit` agents (0: all) after `offset` skipped; `total` says how many match, whatever the page."""
        if limit < 0 or offset < 0:
            raise invalid("PAGE", f"page invalide : limit et offset comptent des agents, pas {limit}, {offset}")
        o = self._owner(owner) if owner else None
        with self._lock:
            found = self._store.listed(owner=o, role=role, archived=archived, limit=limit, offset=offset)
            total = self._store.counted(owner=o, role=role, archived=archived)
            return AgentListing(agents=[self._view(a) for a in found], total=total)

    def owned(self, owner: str) -> Owned:
        """What `owner` has through its agents (archived ones too, newest first) and all their sessions, newest first: what a brick
        above shows of the agents it owns, and through `Owned.current`, the session of the one in a role."""
        o = self._owner(owner)
        with self._lock:
            found = self._store.listed(owner=o)
            sessions = [s for a in found for s in self._sessions.list(owner=_own(a), archived=None).sessions]
            agents = [self._view(a) for a in found]
        return Owned(agents=agents, sessions=sorted(sessions, key=lambda s: s.started_at, reverse=True))

    # --------------------------------------------------------------------------------------------------------------- internals

    def _resolve(self, name: str, birth: Birth | None, caller: Caller) -> Listed:
        """Inside a transaction: the agent a request names, or the one it makes born (`model.target`)."""
        found = self._store.agent(name) if name else None
        owner = self._owner(birth.owner) if birth is not None else None
        a = d.target(name, found, birth.role if birth else "", owner)
        if a is not None:
            return a
        assert birth is not None and owner is not None
        entry = AgentEntry(
            name=name or self._store.free_name(birth.role),
            born_at=self._clock(),
            role=birth.role,
            owner=owner,
            requester=caller,
            title=birth.title,
            model=birth.model,
            effort=birth.effort,
            cwd=birth.cwd,
            brief=birth.brief.strip(),
        )
        return Listed(self._store.add(entry))

    def _speak(self, a: Listed, text: str, caller: Caller) -> Told:
        """`text` told to the agent's current session; to its first one, started with its brief before the text, while it has none."""
        if a.session:
            return self._sessions.tell(Tell(name=a.session, text=_text(text)), caller)
        e = a.entry
        start = Start(owner=_own(a), role=e.role, title=e.title, model=e.model, effort=cast(Effort, e.effort), cwd=e.cwd)
        said = _text(d.first(e.brief, text))
        try:
            return self._sessions.tell(Tell(name=e.name, text=said, start=start), caller)
        except DomainError as err:  # EXISTS: another message started it first, or a session of no agent holds its name
            if err.code != "EXISTS":
                raise
        with self._lock:
            again = self._need(_own(a))
        if again.session:
            return self._sessions.tell(Tell(name=again.session, text=_text(text)), caller)
        return self._sessions.tell(Tell(text=said, start=start), caller)  # its name is held: Session names its session

    def _owner(self, text: str) -> d.Owner:
        """The owner a request names; an agent owner by `agent:<id>` or by its name, kept by its id."""
        o = d.parse_owner(text)
        if o.kind != "agent":
            return o
        with self._lock:
            found = self._store.agent(o.ref) or self._store.agent(f"agent:{o.ref}")
        if found is None:
            raise not_found("OWNER", f"pas d'agent {o.ref!r} pour owner")
        return d.Owner("agent", str(found.entry.id))

    def _need(self, key: str) -> Listed:
        a = self._store.agent(key.strip())
        if a is None:
            raise not_found("UNKNOWN", f"pas d'agent {key!r}")
        return a

    def _view(self, a: Listed) -> AgentView:
        r = a.entry.requester
        return AgentView.of(a, self._sessions.names([r.ref]) if r.kind == "session" else {})


def _own(a: Listed) -> str:
    """The owner its sessions are given: the agent itself."""
    return f"agent:{a.entry.id}"


def _text(text: str) -> str:
    if not text:
        raise invalid("TEXT", "rien à dire : donnez un message (l'agent a déjà reçu son brief)")
    return text
