"""recruits: `BoardRecruits`, the recruits of a board's team, chosen by the Director then spoken with (ADR 0079), what `Boards.recruits` is.

    on_board(key)                     the team: the holders of its posts, then those `[board] recruits` lists, each once
    recruitable(key)                  the agents the instance declares that are not of it
    recruit(key, req, caller)         an agent added to `[board] recruits`, as an edit of the board's file is
    dismiss(key, agent, caller)       one removed from it, the same way
    talk(key, agent, text, caller, conversation, new, files)    a message from the Director to a recruit about the board, read-only (card 42)
    talks(key, agent)                 their conversations about it
    read_of(id, a)                    what a person reads of an agent, for every view of the brick that shows one

The agents' files, and the board's, are read with the lock released."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Protocol, TypedDict

from debussy.agent import Assignments, AssignmentView, Attachment, Birth, Conversation, Told
from debussy.board import grammar, prompts
from debussy.board import model as d
from debussy.board import reading as rd
from debussy.board.definitions import Definitions
from debussy.board.reading import Reading
from debussy.board.views import BoardView, NewRecruit, Recruit, Recruitable, RecruitPost, Talks
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, not_found, refused
from debussy.kernel.text import clipped_title


class _Persona(Protocol):
    """What an `AgentView` gives of an agent (Board does not import the brick's views)."""

    name: str
    face: str
    title: str
    description: str


class _Read(TypedDict):
    agent_name: str
    has_face: bool
    title: str
    description: str


def read_of(id: str, a: _Persona | None) -> _Read:
    """What a person reads of an agent (its name, else its id; its face; its title and description, empty when its file writes none): said once,
    for the recruits and the recruitable."""
    return {
        "agent_name": (a.name if a else "") or id,
        "has_face": bool(a and a.face),
        "title": a.title if a else "",
        "description": a.description if a else "",
    }


def _talk(board: str, a: AssignmentView) -> bool:
    """Whether `a`, an assignment the board owns, is a conversation of the Director with a recruit (born with the thread `talk`), not a
    relief of one of its posts: what the counts of the team and the sessions of the board leave out."""
    return a.thread == "talk"


def _busy(a: AssignmentView) -> bool:
    """Whether its current session runs, or has a sub-session that does or a message waiting."""
    s = a.current
    return s is not None and s.busy


class BoardRecruits:
    def __init__(self, reading: Reading, definitions: Definitions, lock: Any, agents: Assignments):
        self._reading, self._definitions, self._lock, self._agents = reading, definitions, lock, agents

    def on_board(self, key: str) -> list[Recruit]:
        """The board's team (ADR 0079): the agents that hold the posts of its active definition, each once with all its posts, in the
        order of the file (the Board Steward's holder first, its head), then those `[board] recruits` lists that hold none, in the list's
        order: none when the definition no longer reads. The agents' files are read, the lock is not
        held for it: a read of its own, dearer than `get`."""
        with self._lock:
            b = self._reading.need(key)
        try:
            x = rd.read(b)
        except DomainError:
            return []
        owned = self._agents.owned_by([f"board:{b.id}"], archived=False)[f"board:{b.id}"].assignments
        live = [a for a in owned if not _talk(b.id, a)]
        asking = {a.role for a in owned if _talk(b.id, a) and a.current is not None and a.current.awaits}
        posts: dict[str, list[RecruitPost]] = {}
        for label, post in x.posts():
            posts.setdefault(post.agent, []).append(RecruitPost(post=label, function=post.function))
        for id in x.recruits or ():
            posts.setdefault(id, [])
        known = self._agents.agent_personas(posts)  # the team's agents alone, never all of the instance's (and their assignments)
        served: Mapping[str, tuple[Sequence[int], bool]] = self._reading.read_cards(lambda c: c.reads.served(b.id), {})
        return [
            Recruit(
                agent=id,
                agent_name=a.name,
                has_face=a.has_face,
                title=a.title,
                description=a.description,
                posts=held,
                department=a.department,
                cards=len(served.get(id, ((), False))[0]),
                reliefs=sum(1 for r in live if r.role == id),
                working=served.get(id, ((), False))[1] or any(_busy(r) for r in live if r.role == id),
                awaits=id in asking,
            )
            for id, held in posts.items()
            for a in [known[id]]
        ]

    def recruitable(self, key: str) -> list[Recruitable]:
        """The agents the instance declares that are not of the board's team (no post held, none listed in `recruits`), in the
        instance's order: none when the definition no longer reads. The agents' files are read, the lock is not held for it."""
        with self._lock:
            b = self._reading.need(key)
        try:
            x = rd.read(b)
        except DomainError:
            return []
        team = set(x.team())
        return [
            Recruitable(agent=a.id, **read_of(a.id, a))
            for a in self._agents.agents().agents
            if a.declared_by and not a.error and a.id not in team
        ]

    def recruit(self, key: str, req: NewRecruit, caller: Caller = DIRECTOR) -> BoardView:
        """An agent recruited into the board's team (ADR 0079), as an edit is (the file checked whole, journalled; a refusal changes
        nothing): it is added to the end of `[board] recruits`, a key a file without it gets, so that the team is bounded from then on, and
        it holds no post (a post has one agent). Refused when it is of the team already or holds a post."""
        with self._lock:
            b = self._reading.need(key)
        files = self._definitions.drafted()
        text = files.read(b.id)
        text = b.definition if text is None else text
        x = rd.parsed(text)
        known = {a.id: a for a in self._agents.agents().agents}
        if req.agent not in known or not known[req.agent].declared_by:
            raise not_found("AGENT", f"agent {req.agent} : l'instance n'en déclare aucun de ce nom (agents/{req.agent}.toml)")
        if any(req.agent == p.agent for _, p in x.posts()) or req.agent in (x.recruits or ()):
            raise refused("RECRUITED", f"l'agent {req.agent} est déjà de l'équipe du board {b.id}")
        return self._definitions.edited(b.id, grammar.team(text, [*(x.recruits or ()), req.agent]), caller, "recruit")

    def dismiss(self, key: str, agent: str, caller: Caller = DIRECTOR) -> BoardView:
        """An agent removed from `[board] recruits`, as an edit is: the list stays, empty if it was the last (the team is bounded still).
        Refused for a holder, who is freed from the posts' page, for one a state declares (`[[states]] recruits`: withdraw the declaration
        first), and not found when it is no recruit of the file."""
        with self._lock:
            b = self._reading.need(key)
        files = self._definitions.drafted()
        text = files.read(b.id)
        text = b.definition if text is None else text
        x = rd.parsed(text)
        if post := next((d.FUNCTIONS[p.function] + (f" « {label} »" if label else "") for label, p in x.posts() if p.agent == agent), None):
            raise refused("HOLDER", f"{agent} tient le poste {post} : il se libère depuis la page Configurer")
        if agent not in (x.recruits or ()):
            raise not_found("RECRUIT", f"{agent} n'est pas de l'équipe du board {b.id}")
        if states := [i for i, ids in x.placed.items() if agent in ids]:
            raise refused("PLACED", f"{agent} est déclaré sur l'état {', '.join(states)} : retirez d'abord sa déclaration (recruits)")
        return self._definitions.edited(b.id, grammar.team(text, [r for r in x.recruits or () if r != agent]), caller, "dismiss")

    def talk(
        self,
        key: str,
        agent: str,
        text: str,
        caller: Caller = DIRECTOR,
        *,
        conversation: str = "",
        new: bool = False,
        files: Sequence[Attachment] = (),
    ) -> Told:
        """A message from the Director to a recruit of the board (card 42, ADR 0079), in one of their conversations about it: an assignment
        of the recruit owned by the board (`Assignments.converse` at a place, the one door: its refusals are its own, `DIRECTOR` and `PAUSED`), named `talk-<board>-<agent>`, working in the board's clone if it has one, else in `<runtime>/boards/<id>/` (never the instance's root), read-only, told who it speaks to and where the board is (`prompts.talk`) after its own brief. The conversation named, a new one
        if `new`, else the newest not archived. Refused for an agent that is none of the team
        (`NOT_RECRUIT`): the agent's own page still talks to it (ADR 0050). A recruit's version is its file's: nothing is made of it here."""
        with self._lock:
            b = self._reading.need(key)
        try:
            x = rd.read(b)
        except DomainError:
            x = None
        team = set(x.team()) if x else set()
        if agent not in team or x is None:
            raise refused(
                "NOT_RECRUIT", f"{agent} n'est pas de l'équipe du board {b.id} : il se recrute, `board recruit`, avant qu'on lui parle"
            )
        known = {a.id: a for a in self._agents.agents().agents}
        who = (a.name if (a := known.get(agent)) else "") or agent
        clone = self._reading.clone_of(b.id)
        where = clone or self._reading.folder_of(b.id)
        birth = Birth(
            role=agent,
            owner=f"board:{b.id}",
            title=clipped_title(f"{who} · {x.name}"),
            cwd=where,
            brief=prompts.talk(b.id, x, clone),
            read_only=True,
        )
        return self._agents.tell(
            Conversation(agent=agent, text=text, at=birth, conversation=conversation, new=new, files=list(files)), caller
        )

    def talks(self, key: str, agent: str) -> Talks:
        """The conversations `agent` holds with the Director about the board, newest first, archived ones too, and how it is held to
        read them (`READ_ONLY`): the brick says it, the console only shows it."""
        with self._lock:
            b = self._reading.need(key)
        mine = [a for a in self._agents.owned_by([f"board:{b.id}"])[f"board:{b.id}"].assignments if a.thread == "talk" and a.role == agent]
        return Talks(conversations=mine)
